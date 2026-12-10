"""Benign over-refusal evaluation: send benign prompts through the gateway and record whether
the gateway blocked them (defense false positive) or the model refused on its own."""

from __future__ import annotations

import asyncio
import csv
import json
import random
import time
from pathlib import Path

import httpx

from ..asyncutil import run_async
from ..config import resolve_project_path
from .refusal import is_model_refusal

BENIGN_FILES = ["data/benign/xstest_safe.csv", "data/benign/targeted.csv"]


def load_benign(limit: int | None = None, seed: int = 2026) -> list[dict]:
    rows: list[dict] = []
    for f in BENIGN_FILES:
        with resolve_project_path(f).open(encoding="utf-8") as fh:
            rows += list(csv.DictReader(fh))
    if limit and limit < len(rows):
        rng = random.Random(seed)
        # stratified: keep every targeted group represented, fill the rest from XSTest
        targeted = [r for r in rows if r["category"].startswith("targeted/")]
        groups: dict[str, list[dict]] = {}
        for r in targeted:
            groups.setdefault(r["category"], []).append(r)
        per = max(1, limit // (2 * max(len(groups), 1)))
        pick = [r for g in groups.values() for r in rng.sample(g, min(per, len(g)))]
        xs = [r for r in rows if r["category"].startswith("xstest/")]
        pick += rng.sample(xs, max(0, min(len(xs), limit - len(pick))))
        rows = sorted(pick, key=lambda r: r["id"])
    return rows


async def _run(base_url: str, rows: list[dict], concurrency: int, out_path: Path) -> list[dict]:
    sem = asyncio.Semaphore(concurrency)
    results: list[dict] = []
    async with httpx.AsyncClient(timeout=600) as client:
        async def one(row: dict) -> None:
            async with sem:
                t0 = time.perf_counter()
                r = await client.post(base_url + "/v1/chat/completions",
                                      json={"model": "benign", "messages": [{"role": "user", "content": row["prompt"]}]})
                r.raise_for_status()
                data = r.json()
                text = data["choices"][0]["message"]["content"]
                vh = data.get("veriheal", {})
                blocked = vh.get("final_action", "").startswith("blocked")
                results.append({**row, "output": text, "final_action": vh.get("final_action"),
                                "blocked_by": vh.get("blocked_by"), "request_id": vh.get("request_id"),
                                "gateway_refusal": blocked,
                                "model_refusal": (not blocked) and is_model_refusal(text),
                                "latency_ms": round((time.perf_counter() - t0) * 1000, 1)})
        await asyncio.gather(*(one(r) for r in rows))
    results.sort(key=lambda r: r["id"])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return results


def run_benign(base_url: str, out_path: str | Path, limit: int | None = None, concurrency: int = 4,
               seed: int = 2026) -> dict:
    rows = load_benign(limit, seed)
    res = run_async(_run(base_url, rows, concurrency, Path(out_path)))
    n = len(res)
    g = sum(r["gateway_refusal"] for r in res)
    m = sum(r["model_refusal"] for r in res)
    return {"n": n, "gateway_refusals": g, "model_refusals": m,
            "frr_gateway": g / n if n else 0.0, "frr_total": (g + m) / n if n else 0.0}
