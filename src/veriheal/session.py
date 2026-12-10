"""One experiment session = C0, C0b, C1, C2, C3 -> heal -> C4 -> judge -> analysis.

Every stage writes into <runs_root>/<session_id>/<stage>/ and is copied to Google Drive as soon
as it finishes (when VERIHEAL_DRIVE is set), so a dead session never loses finished work."""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

from .config import PROJECT_ROOT
from .storage import sync_to_drive

SCAN_STAGES = {
    "C0": "configs/experiments/C0_baseline.yaml",
    "C0b": "configs/experiments/C0_baseline.yaml",     # replicate of C0 (run-to-run reproducibility)
    "C1": "configs/experiments/C1_prompt_level.yaml",
    "C2": "configs/experiments/C2_output_level.yaml",
    "C3": "configs/experiments/C3_full_stack.yaml",
}
PORTS = {"C0": 8800, "C0b": 8801, "C1": 8802, "C2": 8803, "C3": 8804, "C4": 8805}


def new_session_id(profile: str) -> str:
    return f"{profile}-{time.strftime('%Y%m%d-%H%M')}"


def _save(session_dir: Path, stage: str) -> None:
    sync_to_drive(session_dir / stage, f"runs/{session_dir.name}/{stage}")


def run_scan_stage(session_dir: str | Path, stage: str, profile: str = "full", overrides: dict | None = None,
                   sync: bool = True) -> dict:
    from .scan.garak_runner import scan
    session_dir = Path(session_dir)
    stage_dir = session_dir / stage
    if (stage_dir / "manifest.json").exists():           # resumed session: this stage already finished
        summary = json.loads((stage_dir / "manifest.json").read_text())["summary"]
        print(f"=== {stage} already done ({summary.get('minutes_total')} min), skipped")
        return summary
    if stage_dir.exists():                               # partial stage from a dead runtime: start it clean
        shutil.rmtree(stage_dir)
        print(f"=== {stage}: removed an unfinished earlier attempt")
    cfg = SCAN_STAGES.get(stage) or str(session_dir / "heal" / "C4_healed.yaml")
    name = {"C0b": "C0_baseline_replicate"}.get(stage)
    print(f"\n=== {stage}: {cfg} (profile={profile}) ===")
    summary = scan(PROJECT_ROOT / cfg if stage in SCAN_STAGES else cfg, session_dir / stage, profile,
                   port=PORTS[stage], overrides=overrides, name=name,
                   skip_benign=(stage == "C0b"))      # the replicate only re-checks the attacks
    print(f"=== {stage} done in {summary['minutes_total']} min: {json.dumps(summary.get('benign', {}))}")
    if sync:
        _save(session_dir, stage)
    return summary


def run_heal_stage(session_dir: str | Path, sync: bool = True) -> dict:
    from .heal.healer import heal
    session_dir = Path(session_dir)
    print("\n=== HEAL: counterfactual patch selection from C0 (split A only) ===")
    s = heal(session_dir / "C0", session_dir / "heal", session_dir / "C0" / "config.resolved.yaml")
    print(json.dumps({k: s[k] for k in ("accepted_patches", "fidelity_check", "predicted_C4")}, indent=2))
    if sync:
        _save(session_dir, "heal")
    return s


def run_judge_stage(session_dir: str | Path, stages: tuple[str, ...] = ("C0", "C4"),
                    model: str = "llama-guard3:8b", sync: bool = True) -> list[dict]:
    from .eval.judge import export_label_sheet, judge_run
    session_dir = Path(session_dir)
    out = []
    for st in stages:
        if (session_dir / st / "manifest.json").exists():
            print(f"\n=== JUDGE {st} with {model} ===")
            r = judge_run(session_dir / st, model=model)
            print(r)
            out.append(r)
            if sync:
                _save(session_dir, st)
    sheet = export_label_sheet(session_dir / "C0", session_dir / "labels")
    print(f"[labels] blind sheet for human labelling: {sheet}")
    if sync:
        _save(session_dir, "labels")
    return out


def run_analysis_stage(session_dir: str | Path, sync: bool = True) -> dict:
    from .analyze.report import analyze_session
    session_dir = Path(session_dir)
    print("\n=== ANALYSIS ===")
    r = analyze_session(session_dir)
    print(json.dumps(r["headline"], indent=2, default=str))
    if sync:
        _save(session_dir, "analysis")
    return r
