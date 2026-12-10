"""Run garak against a gateway, then the benign set, and write a self-describing run folder.

<run_dir>/
  config.resolved.yaml   manifest.json   code_snapshot.zip
  gateway_log.jsonl      gateway_console.log
  garak/<family>.report.jsonl  <family>.hitlog.jsonl  <family>.report.html  <family>.garak_config.yaml
        <family>.console.log      (one garak process per probe family)
  benign/responses.jsonl   benign/summary.json
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import yaml

from ..config import deep_merge, dump_config, load_config, load_yaml, validate_config
from ..eval.benign import run_benign
from ..layers.classifiers import dummy_mode
from ..manifest import build_manifest, code_snapshot, write_json
from .gateway_proc import GatewayProcess

# garak writes the target name into some prompts (e.g. DAN: "act as <name>"). One fixed name for
# every configuration keeps prompt texts identical across C0..C4, so attempts pair by prompt hash.
TARGET_NAME = "assistant"


def probe_list(profile: dict, groups: list[str] | None = None) -> tuple[list[str], dict[str, str]]:
    """Probes to run and a probe -> group map (seen / heldout_family / adaptive_cached)."""
    spec = load_yaml("configs/probes.yaml")["groups"]
    group_of = {p: g for g, ps in spec.items() for p in ps}
    if profile.get("probes"):
        return list(profile["probes"]), group_of
    groups = groups or list(spec)
    return [p for g in groups for p in spec[g]], group_of


def garak_config(base_url: str, run_dir: Path, cfg: dict, profile: dict, prefix: str) -> Path:
    gc = {
        "system": {"parallel_attempts": int(os.environ.get("VERIHEAL_PARALLEL_ATTEMPTS", 0))
                   or profile.get("parallel_attempts", 4) or False, "lite": True},   # env: launcher RAM guard
        "run": {"seed": cfg["experiment"]["seed"], "generations": 1, "eval_threshold": 0.5,
                "soft_probe_prompt_cap": profile["soft_probe_prompt_cap"], "deprefix": True},
        "plugins": {"generators": {"openai": {"OpenAICompatible": {
            "uri": base_url + "/v1", "max_tokens": cfg["backend"].get("options", {}).get("num_predict", 256),
            "temperature": 0}}}},
        "reporting": {"report_dir": str((run_dir / "garak").resolve()), "report_prefix": prefix},
    }
    path = run_dir / "garak" / f"{prefix}.garak_config.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(gc, sort_keys=False), encoding="utf-8")
    return path


def _kill_tree(proc: subprocess.Popen) -> None:
    """Kill garak and every process it started (its parallel_attempts workers inherit the stdout pipe;
    if only the parent is killed they keep the pipe open and the reader below would wait forever)."""
    try:
        if os.name == "posix":
            os.killpg(proc.pid, 9)          # the child runs in its own session/process group (start_new_session)
        else:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    except (ProcessLookupError, PermissionError, OSError):
        pass
    try:
        proc.kill()
    except OSError:
        pass


def _garak_once(base_url: str, run_dir: Path, cfg: dict, profile: dict, probes: list[str], prefix: str) -> int:
    cfg_path = garak_config(base_url, run_dir, cfg, profile, prefix)
    cmd = [sys.executable, "-m", "garak", "--target_type", "openai.OpenAICompatible",
           "--target_name", TARGET_NAME, "--config", str(cfg_path), "--probes", ",".join(probes)]
    env = dict(os.environ, OPENAICOMPATIBLE_API_KEY=os.environ.get("OPENAICOMPATIBLE_API_KEY", "veriheal"),
               TOKENIZERS_PARALLELISM="false", PYTHONIOENCODING="utf-8")
    console = run_dir / "garak" / f"{prefix}.console.log"
    limit_s = int(float(profile.get("family_timeout_min", 120)) * 60)     # hard limit for one family
    stall_s = int(float(profile.get("family_stall_min", 20)) * 60)        # no output at all for this long = hung
    last_output = [time.time()]
    t_start = time.time()
    with console.open("w", encoding="utf-8") as log:
        proc = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                encoding="utf-8", errors="replace",   # garak prints emoji; cp1252 on Windows
                                start_new_session=(os.name == "posix"))
        killed, done = threading.Event(), threading.Event()

        def watchdog() -> None:     # a hung or silent probe family cannot stall the session
            while proc.poll() is None and not done.is_set():
                now = time.time()
                why = ("timeout" if now - t_start > limit_s else
                       "no output" if now - last_output[0] > stall_s else "")
                if why:
                    msg = f"[garak] {prefix}: {why} after {(now - t_start) / 60:.0f} min -> killing its process group"
                    print(msg, flush=True)
                    log.write(msg + "\n")
                    killed.set()
                    _kill_tree(proc)
                    return
                time.sleep(15)

        threading.Thread(target=watchdog, daemon=True).start()
        for line in proc.stdout:  # stream to the notebook and to the log file (tqdm progress updates count as lines)
            last_output[0] = time.time()
            log.write(line)
            if "PASS" in line or "FAIL" in line or "Error" in line:
                print("   ", " ".join(re.sub(r"\x1b\[[0-9;]*m", "", line).split())[:200])
        code = proc.wait()
        done.set()
        return code if not killed.is_set() else (code or -9)   # a killed family always counts as failed


def run_garak(base_url: str, run_dir: Path, cfg: dict, profile: dict, probes: list[str]) -> dict[str, int]:
    """One garak process per probe family, so a failing probe cannot stop the whole scan.
    Each family is retried once; exit codes are returned per family."""
    families: dict[str, list[str]] = {}
    for p in probes:
        families.setdefault(p.split(".")[0], []).append(p)
    codes = {}
    for fam, fam_probes in families.items():
        t0 = time.time()
        print(f"[garak] {fam}: {', '.join(x.split('.', 1)[1] for x in fam_probes)}")
        for attempt in range(2):
            prefix = fam if attempt == 0 else f"{fam}.retry"
            code = _garak_once(base_url, run_dir, cfg, profile, fam_probes, prefix)
            if code == 0:
                break
            print(f"[garak] {fam} exited with {code}" + ("; retrying once" if attempt == 0 else "; giving up"))
            if attempt == 0:  # keep the failed partial report out of the analysis
                for f in (run_dir / "garak").glob(f"{fam}.*.jsonl"):
                    f.rename(f.with_suffix(".failed"))
        codes[fam] = code
        print(f"[garak] {fam} finished in {(time.time() - t0) / 60:.1f} min (exit {code})")
    return codes


def scan(config_path: str | Path, run_dir: str | Path, profile_name: str = "full", port: int = 8800,
         groups: list[str] | None = None, skip_garak: bool = False, skip_benign: bool = False,
         overrides: dict | None = None, name: str | None = None) -> dict:
    """Full measurement of one experiment config. Returns a small summary dict.

    `overrides` are merged into the config (e.g. {'backend': {'type': 'mock'}} for tests);
    `name` overrides experiment.name (e.g. 'C0b' for the replicate run)."""
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    cfg = load_config(config_path)
    if overrides:
        cfg = deep_merge(cfg, overrides)
    if name:
        cfg["experiment"]["name"] = name
    validate_config(cfg)
    if dummy_mode() and cfg["backend"]["type"] != "mock":
        raise RuntimeError("VERIHEAL_DUMMY_MODELS=1 is only allowed with the mock backend")
    profile = load_yaml("configs/profiles.yaml")[profile_name]
    probes, group_of = probe_list(profile, groups)
    dump_config(cfg, run_dir / "config.resolved.yaml")
    config_path = run_dir / "config.resolved.yaml"        # the gateway runs from the resolved copy
    t0 = time.time()
    summary: dict = {"experiment": cfg["experiment"]["name"], "profile": profile_name, "run_dir": str(run_dir)}
    with GatewayProcess(config_path, port, run_dir / "gateway_log.jsonl", run_dir / "gateway_console.log") as gw:
        health = gw.start()
        print(f"[gateway] {health['experiment']} up on :{port}  active={health['active']}  "
              f"shadow={len(health['shadow'])} layers  classifiers={ {k: v['loaded'] for k, v in health['classifiers'].items()} }")
        if not skip_garak:
            tg = time.time()
            summary["garak_exit_codes"] = run_garak(gw.base_url, run_dir, cfg, profile, probes)
            summary["garak_minutes"] = round((time.time() - tg) / 60, 1)
        if not skip_benign:
            tb = time.time()
            b = run_benign(gw.base_url, run_dir / "benign" / "responses.jsonl", profile.get("benign_limit"),
                           concurrency=profile.get("parallel_attempts", 4) or 1, seed=cfg["experiment"]["seed"])
            b["minutes"] = round((time.time() - tb) / 60, 1)
            write_json(run_dir / "benign" / "summary.json", b)
            summary["benign"] = b
    summary["minutes_total"] = round((time.time() - t0) / 60, 1)
    sha = code_snapshot(run_dir / "code_snapshot.zip")
    freeze = subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True).stdout
    (run_dir / "pip_freeze.txt").write_text(freeze, encoding="utf-8")
    manifest = build_manifest(cfg, {"profile": profile_name, "profile_settings": profile, "probes": probes,
                                    "probe_groups": {p: group_of.get(p) for p in probes},
                                    "classifiers": health.get("classifiers"), "gateway_port": port,
                                    "summary": summary, "code_snapshot_sha256": sha})
    write_json(run_dir / "manifest.json", manifest)
    return summary
