"""Copy run folders to Google Drive with rclone (when configured) so nothing is lost if a
Kaggle/Colab session dies. Set VERIHEAL_DRIVE (e.g. 'gdrive:veriheal') to enable."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


def drive_remote() -> str | None:
    remote = os.environ.get("VERIHEAL_DRIVE")
    return remote if remote and shutil.which("rclone") else None


def sync_to_drive(local: str | Path, remote_subpath: str, quiet: bool = False) -> bool:
    """rclone copy local -> <VERIHEAL_DRIVE>/<remote_subpath>. Returns True on success."""
    remote = drive_remote()
    if not remote:
        if not quiet:
            print(f"[drive] skipped (VERIHEAL_DRIVE/rclone not set): {local}")
        return False
    dest = f"{remote.rstrip('/')}/{remote_subpath.strip('/')}"
    cmd = ["rclone", "copy", str(local), dest, "--transfers", "8", "--checkers", "16"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    ok = r.returncode == 0
    if not quiet or not ok:
        print(f"[drive] {'OK' if ok else 'FAILED'}: {local} -> {dest}" + ("" if ok else "\n" + r.stderr[-1000:]))
    return ok
