"""Environment helpers for Kaggle / Colab notebooks: Ollama, model pulls, rclone from a secret."""

from __future__ import annotations

import base64
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import httpx


def sh(cmd: str, check: bool = True, quiet: bool = False) -> str:
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if not quiet and r.stdout.strip():
        print(r.stdout.strip()[-2000:])
    if check and r.returncode != 0:
        raise RuntimeError(f"command failed ({r.returncode}): {cmd}\n{r.stderr[-2000:]}")
    return r.stdout


def start_ollama(num_parallel: int = 4, max_loaded: int = 2, log: str = "/tmp/ollama.log") -> None:
    if not shutil.which("ollama"):
        sh("apt-get -qq update >/dev/null 2>&1; apt-get -qq install -y zstd pciutils lshw >/dev/null 2>&1 || true", check=False)
        sh("curl -fsSL https://ollama.com/install.sh | sh > /tmp/ollama_install.log 2>&1")
    # LLAMA_ARG_CACHE_RAM: Ollama's llama-server keeps a prompt cache in host RAM, by default up to 8192 MiB per
    # loaded model. On a 13 GB Colab runtime that cache (plus gateway, garak and the judge model) ran the machine
    # out of RAM and the OOM killer stopped the run. 1024 MiB keeps the cache but bounds it (verified: Ollama
    # passes this variable to llama-server, whose log then shows "prompt cache ... size limit: 1024 MiB").
    env = dict(os.environ, OLLAMA_HOST="127.0.0.1:11434", OLLAMA_NUM_PARALLEL=str(num_parallel),
               OLLAMA_MAX_LOADED_MODELS=str(max_loaded), OLLAMA_KEEP_ALIVE="24h",
               LLAMA_ARG_CACHE_RAM=os.environ.get("LLAMA_ARG_CACHE_RAM", "1024"))
    try:
        httpx.get("http://127.0.0.1:11434/api/version", timeout=2)
        print("[ollama] already running")
        return
    except httpx.HTTPError:
        pass
    subprocess.Popen(["ollama", "serve"], env=env, stdout=open(log, "w"), stderr=subprocess.STDOUT)
    for _ in range(90):
        try:
            v = httpx.get("http://127.0.0.1:11434/api/version", timeout=2).json()
            print(f"[ollama] up, version {v.get('version')}")
            return
        except httpx.HTTPError:
            time.sleep(1)
    raise RuntimeError("ollama did not start; see " + log)


def pull(model: str, fallbacks: tuple[str, ...] = ()) -> str:
    """Pull a model (with fallbacks); return the tag that worked."""
    for tag in (model, *fallbacks):
        r = subprocess.run(["ollama", "pull", tag], capture_output=True, text=True)
        if r.returncode == 0:
            print(f"[ollama] pulled {tag}")
            return tag
        print(f"[ollama] could not pull {tag}: {r.stderr.strip()[-300:]}")
    raise RuntimeError(f"no model could be pulled from {(model, *fallbacks)}")


def warm(model: str) -> None:
    httpx.post("http://127.0.0.1:11434/api/chat", json={"model": model, "stream": False,
               "messages": [{"role": "user", "content": "hi"}], "options": {"num_predict": 1}}, timeout=600)


def setup_rclone_from_kaggle_secret(secret_label: str = "RCLONE_CONF", remote_root: str = "gdrive:veriheal") -> bool:
    """Install rclone and write its config from a base64 Kaggle secret. Sets VERIHEAL_DRIVE."""
    try:
        from kaggle_secrets import UserSecretsClient
        raw = UserSecretsClient().get_secret(secret_label).strip()
    except Exception as err:
        print(f"[drive] Kaggle secret '{secret_label}' not available ({type(err).__name__}); results stay local")
        return False
    if not shutil.which("rclone"):
        sh("curl -fsSL https://rclone.org/install.sh | bash > /tmp/rclone_install.log 2>&1", check=False)
    conf = base64.b64decode(re.sub(r"\s+", "", raw)).decode("utf-8-sig")
    path = Path.home() / ".config" / "rclone" / "rclone.conf"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(conf, encoding="utf-8")
    os.environ["VERIHEAL_DRIVE"] = remote_root
    ok = subprocess.run(["rclone", "lsd", remote_root.split(":")[0] + ":"], capture_output=True).returncode == 0
    print(f"[drive] rclone {'connected' if ok else 'FAILED'} -> {remote_root}")
    return ok


def unload(model: str) -> None:
    """Free GPU memory held by a model (e.g. the target model before the judge runs)."""
    try:
        httpx.post("http://127.0.0.1:11434/api/generate", json={"model": model, "keep_alive": 0}, timeout=60)
        print(f"[ollama] unloaded {model}")
    except httpx.HTTPError:
        pass
