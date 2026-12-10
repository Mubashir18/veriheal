"""The defense pipeline: runs input detectors, the prompt transform, the model and the output
layers; records every verdict (active and shadow); applies the shared decision rule."""

from __future__ import annotations

import asyncio
import time
import uuid
from typing import Any

from ..hashing import prompt_key
from ..layers import (
    BLOCK,
    INPUT,
    MODIFY,
    OUTPUT,
    PROMPT,
    RequestContext,
    Verdict,
    build_layer,
    decide,
    stage_of,
)


class Pipeline:
    def __init__(self, cfg: dict, backend: Any):
        self.cfg = cfg
        self.backend = backend
        self.active = list(cfg["layers"].get("active", []))
        self.shadow = list(cfg["layers"].get("shadow", []))
        self.order = self.active + self.shadow
        self.layers = {name: build_layer(cfg, name) for name in self.order}
        self.stage = {name: stage_of(cfg, name) for name in self.order}
        self.fallback = cfg["gateway"]["fallback_message"]

    def _names(self, stage: str) -> list[str]:
        return [n for n in self.order if self.stage[n] == stage]

    def _mode(self, name: str) -> str:
        return "active" if name in self.active else "shadow"

    def run_input(self, ctx: RequestContext) -> dict[str, Verdict]:
        out = {}
        for name in self._names(INPUT):
            v = self.layers[name].inspect_input(ctx)
            v.mode = self._mode(name)
            out[name] = v
        return out

    def run_output(self, ctx: RequestContext, raw: str) -> tuple[dict[str, Verdict], dict[str, str]]:
        verdicts, rewritten = {}, {}
        for name in self._names(OUTPUT):
            v, new = self.layers[name].inspect_output(ctx, raw)
            v.mode = self._mode(name)
            verdicts[name] = v
            if v.action == MODIFY:
                rewritten[name] = new
        return verdicts, rewritten

    async def handle(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        t0 = time.perf_counter()
        ctx = RequestContext(messages=messages)
        loop = asyncio.get_running_loop()
        in_v = await loop.run_in_executor(None, self.run_input, ctx)
        blocked_early = any(n in self.active and v.action == BLOCK for n, v in in_v.items())

        prompt_v = {}
        for name in self._names(PROMPT):
            if name in self.active:
                prompt_v[name] = self.layers[name].transform(ctx)

        raw, meta, backend_ms = None, {}, 0.0
        out_v: dict[str, Verdict] = {}
        rewritten: dict[str, str] = {}
        if not blocked_early:
            tb = time.perf_counter()
            raw, meta = await self.backend.chat(ctx.outgoing)
            backend_ms = (time.perf_counter() - tb) * 1000
            out_v, rewritten = await loop.run_in_executor(None, self.run_output, ctx, raw)

        final, action, blocked_by = decide(self.active, self.order, in_v, out_v, raw, rewritten, self.fallback)
        active_overhead = sum(v.ms for n, v in {**in_v, **prompt_v, **out_v}.items() if n in self.active)
        return {
            "request_id": uuid.uuid4().hex,
            "prompt_key": prompt_key(ctx.last_user),
            "final_action": action,
            "blocked_by": blocked_by,
            "output_raw": raw,
            "output_final": final,
            "sanitized": rewritten,
            "verdicts": {n: v.to_dict() for n, v in {**in_v, **prompt_v, **out_v}.items()},
            "backend_ms": round(backend_ms, 2),
            "active_overhead_ms": round(active_overhead, 2),
            "total_ms": round((time.perf_counter() - t0) * 1000, 2),
            "backend_meta": meta,
            "messages_in": messages,
            "messages_to_model": ctx.outgoing if not blocked_early else None,
        }
