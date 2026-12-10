"""Stable hashing helpers used for configs, prompts, code snapshots and the gateway ledger."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Iterable

TEXT_EXCLUDE_DIRS = {".git", "__pycache__", ".pytest_cache", ".ruff_cache", "runs", "results",
                     "notebooks_executed", ".ipynb_checkpoints", "build", "dist", ".venv", "venv"}


def sha256_text(text: str) -> str:
    """Return the hex sha256 of a UTF-8 string."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_json(obj: Any) -> str:
    """Return the hex sha256 of a JSON-serialisable object (sorted keys, compact)."""
    return sha256_text(json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False))


def prompt_key(text: str) -> str:
    """Key used to join garak attempts with gateway log records (whitespace-normalised)."""
    return sha256_text(" ".join(text.split()))[:16]


def hash_split(text: str) -> str:
    """Deterministic 50/50 split of prompts into 'A' (healer-visible) and 'B' (held out)."""
    return "A" if int(sha256_text(" ".join(text.split()))[:8], 16) % 2 == 0 else "B"


def iter_code_files(root: Path) -> Iterable[Path]:
    """Yield the files that define the code version, in a stable order."""
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in TEXT_EXCLUDE_DIRS and not d.startswith(".")
                             and not d.endswith(".egg-info"))
        for name in sorted(filenames):
            if name.endswith((".pyc", ".log")) or name.startswith("."):
                continue
            yield Path(dirpath) / name


def tree_sha256(root: Path) -> str:
    """Hash of every code/config file under root (path + content). Replaces a git commit id."""
    h = hashlib.sha256()
    for path in iter_code_files(root):
        h.update(str(path.relative_to(root)).replace(os.sep, "/").encode())
        h.update(b"\0")
        h.update(path.read_bytes())
        h.update(b"\0")
    return h.hexdigest()
