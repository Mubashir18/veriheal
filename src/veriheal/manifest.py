"""Run manifests and code snapshots: everything needed to say exactly how a result was made."""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import Any

import httpx

from .config import PROJECT_ROOT, config_id
from .hashing import iter_code_files, tree_sha256


def _version(pkg: str) -> str | None:
    try:
        from importlib.metadata import version
        return version(pkg)
    except Exception:
        return None


def gpu_info() -> list[str]:
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=20)
        return [line.strip() for line in out.stdout.splitlines() if line.strip()]
    except Exception:
        return []


def ollama_info(cfg: dict) -> dict[str, Any]:
    if cfg["backend"]["type"] != "ollama":
        return {"backend": cfg["backend"]["type"]}
    from .gateway.backends import ollama_url
    url = ollama_url(cfg)
    info: dict[str, Any] = {"url": url, "model": cfg["backend"]["model"]}
    try:
        info["ollama_version"] = httpx.get(f"{url}/api/version", timeout=10).json().get("version")
        for m in httpx.get(f"{url}/api/tags", timeout=10).json().get("models", []):
            if m.get("name") == cfg["backend"]["model"] or m.get("model") == cfg["backend"]["model"]:
                info["model_digest"] = m.get("digest")
                info["model_details"] = m.get("details")
    except Exception as err:
        info["error"] = str(err)
    return info


def code_snapshot(dest_zip: Path) -> str:
    """Zip the exact code + configs + data used, return the tree hash."""
    dest_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest_zip, "w", zipfile.ZIP_DEFLATED) as z:
        for path in iter_code_files(PROJECT_ROOT):
            z.write(path, path.relative_to(PROJECT_ROOT).as_posix())
    return tree_sha256(PROJECT_ROOT)


def build_manifest(cfg: dict, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "experiment": cfg["experiment"]["name"],
        "config_id": config_id(cfg),
        "code_tree_sha256": tree_sha256(PROJECT_ROOT),
        "veriheal_version": _version("veriheal"),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "packages": {p: _version(p) for p in ("garak", "torch", "transformers", "fastapi", "httpx", "pandas")},
        "gpu": gpu_info(),
        "ollama": ollama_info(cfg),
        "seed": cfg["experiment"]["seed"],
        "generation_options": cfg["backend"].get("options"),
        "env": {k: os.environ.get(k) for k in ("KAGGLE_KERNEL_RUN_TYPE", "KAGGLE_URL_BASE", "COLAB_GPU",
                                               "VERIHEAL_DUMMY_MODELS") if os.environ.get(k)},
        **(extra or {}),
    }


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
