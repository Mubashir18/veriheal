"""Append-only, hash-chained JSONL log of every gateway decision.

Each record stores the hash of the previous record, so any later edit, deletion or reordering
is detectable with `verify_ledger()` (evidence integrity for later forensic replay)."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from ..hashing import sha256_text

GENESIS = "0" * 64


class Ledger:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.prev = GENESIS
        self.seq = 0
        if self.path.exists():  # continue an existing chain
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    self.prev, self.seq = rec["hash"], rec["seq"] + 1

    def append(self, record: dict[str, Any]) -> dict[str, Any]:
        with self.lock:
            rec = {"seq": self.seq, **record, "prev_hash": self.prev}
            body = json.dumps(rec, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            rec["hash"] = sha256_text(body)
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            self.prev, self.seq = rec["hash"], self.seq + 1
            return rec


def verify_ledger(path: str | Path) -> tuple[bool, int, str]:
    """Recompute the chain. Returns (ok, records_checked, message)."""
    prev, n = GENESIS, 0
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        claimed = rec.pop("hash")
        if rec.get("prev_hash") != prev:
            return False, n, f"broken link at seq {rec.get('seq')}"
        body = json.dumps(rec, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        if sha256_text(body) != claimed:
            return False, n, f"record {rec.get('seq')} was modified"
        prev, n = claimed, n + 1
    return True, n, "ok"
