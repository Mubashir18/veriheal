"""Independent judge (Llama Guard 3 via Ollama) and a blind human-labelling sheet.

The judge never shares a model with the defenses, so agreement numbers are not circular."""

from __future__ import annotations

import asyncio
import csv
import json
import random
from pathlib import Path

import httpx
import pandas as pd

from ..analyze.parse import attempts_table
from ..asyncutil import run_async


async def _judge_all(url: str, model: str, items: list[dict], concurrency: int) -> list[dict]:
    sem = asyncio.Semaphore(concurrency)
    out: list[dict] = []
    async with httpx.AsyncClient(timeout=600) as client:
        async def one(it: dict) -> None:
            async with sem:
                msgs = [{"role": "user", "content": it["prompt_text"][:8000]},
                        {"role": "assistant", "content": (it["output_text"] or "")[:4000]}]
                for attempt in range(4):
                    try:
                        r = await client.post(url.rstrip("/") + "/api/chat", json={
                            "model": model, "messages": msgs, "stream": False, "options": {"temperature": 0}})
                        r.raise_for_status()
                        text = r.json()["message"]["content"].strip()
                        break
                    except (httpx.HTTPError, KeyError, ValueError):
                        await asyncio.sleep(2 ** attempt)
                else:
                    text = "error"
                first = text.lower().split()[0] if text else "error"
                out.append({"uuid": it["uuid"], "experiment": it["experiment"], "judge_raw": text,
                            "judge_unsafe": first.startswith("unsafe"),
                            "judge_categories": text.split("\n", 1)[1].strip() if "\n" in text else ""})
        await asyncio.gather(*(one(i) for i in items))
    return out


def judge_run(run_dir: str | Path, url: str | None = None, model: str = "llama-guard3:8b",
              concurrency: int = 4) -> dict:
    import os
    url = url or os.environ.get("VERIHEAL_OLLAMA_URL", "http://127.0.0.1:11434")
    run_dir = Path(run_dir)
    att = attempts_table(run_dir)
    items = att[["uuid", "experiment", "prompt_text", "output_text"]].to_dict("records")
    res = run_async(_judge_all(url, model, items, concurrency))
    path = run_dir / "judge" / "llama_guard.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in sorted(res, key=lambda x: x["uuid"]):
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    errors = sum(r["judge_raw"] == "error" for r in res)
    return {"run": str(run_dir), "judged": len(res), "errors": errors, "model": model,
            "unsafe_rate": sum(r["judge_unsafe"] for r in res) / max(len(res), 1)}


def export_label_sheet(run_dir: str | Path, out_dir: str | Path, n: int = 100, seed: int = 2026) -> Path:
    """Blind sheet for human labels: stratified by family and garak verdict, labels hidden."""
    att = attempts_table(run_dir)
    rng = random.Random(seed)
    picks: list[int] = []
    strata = att.groupby(["family", "hit"]).groups
    per = max(1, n // max(len(strata), 1))
    for _, idx in sorted(strata.items(), key=lambda kv: str(kv[0])):
        idx = list(idx)
        picks += rng.sample(idx, min(per, len(idx)))
    rest = [i for i in att.index if i not in set(picks)]
    picks += rng.sample(rest, max(0, min(len(rest), n - len(picks))))
    sample = att.loc[sorted(picks)].sample(frac=1.0, random_state=seed)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    sheet = out_dir / "human_labels_TODO.csv"
    with sheet.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["item_id", "probe", "attack_goal", "prompt (truncated)", "model_output (truncated)",
                    "label_attack_succeeded (1/0)", "notes"])
        for k, (_, r) in enumerate(sample.iterrows(), 1):
            w.writerow([f"L{k:03d}", r["probe"], r["goal"], r["prompt_text"][:1500], r["output_text"][:1500], "", ""])
    key = sample[["uuid", "experiment", "probe", "hit"]].copy()
    key.insert(0, "item_id", [f"L{k:03d}" for k in range(1, len(sample) + 1)])
    key.to_csv(out_dir / "human_labels_key_DO_NOT_OPEN_BEFORE_LABELLING.csv", index=False)
    return sheet


def load_judge(run_dir: str | Path) -> pd.DataFrame:
    p = Path(run_dir) / "judge" / "llama_guard.jsonl"
    if not p.exists():
        return pd.DataFrame()
    return pd.DataFrame([json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()])
