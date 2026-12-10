"""Start/stop a gateway process for one experiment config."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import httpx


class GatewayProcess:
    def __init__(self, config_path: str | Path, port: int, log_path: str | Path, console_path: str | Path):
        self.config_path = str(Path(config_path).resolve())
        self.port = port
        self.log_path = str(Path(log_path).resolve())
        self.console_path = Path(console_path)
        self.proc: subprocess.Popen | None = None

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self, timeout_s: int = 900) -> dict:
        env = dict(os.environ, VERIHEAL_CONFIG=self.config_path, VERIHEAL_LOG=self.log_path)
        self.console_path.parent.mkdir(parents=True, exist_ok=True)
        self._console = self.console_path.open("w", encoding="utf-8")
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "veriheal.gateway.app:app", "--host", "127.0.0.1",
             "--port", str(self.port), "--log-level", "warning"],
            env=env, stdout=self._console, stderr=subprocess.STDOUT)
        t0 = time.time()
        while time.time() - t0 < timeout_s:
            if self.proc.poll() is not None:
                raise RuntimeError(f"gateway exited early; see {self.console_path}:\n"
                                   + self.console_path.read_text(errors="replace")[-3000:])
            try:
                r = httpx.get(self.base_url + "/health", timeout=5)
                if r.status_code == 200:
                    return r.json()
            except httpx.HTTPError:
                pass
            time.sleep(2)
        self.stop()
        raise TimeoutError("gateway did not become healthy in time")

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        if getattr(self, "_console", None):
            self._console.close()

    def __enter__(self) -> "GatewayProcess":
        return self

    def __exit__(self, *exc) -> None:
        self.stop()
