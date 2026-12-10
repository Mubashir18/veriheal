"""OpenAI-compatible HTTP gateway. garak (and the benign runner) talk to it as a black box.

Run:  veriheal gateway --config configs/experiments/C3_full_stack.yaml --port 8800 --log run/gateway_log.jsonl
"""

from __future__ import annotations

import os
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from ..config import config_id, load_config, validate_config
from ..layers.classifiers import LOADED_MODELS
from .backends import make_backend
from .ledger import Ledger
from .pipeline import Pipeline

STATE: dict[str, Any] = {}


def _content_to_text(content: Any) -> str:
    """OpenAI messages may carry content as a string or as a list of parts."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(p.get("text", "") for p in content if isinstance(p, dict))
    return "" if content is None else str(content)


@asynccontextmanager
async def lifespan(app: FastAPI):
    cfg = load_config(os.environ["VERIHEAL_CONFIG"])
    validate_config(cfg)
    STATE["cfg"] = cfg
    STATE["cfg_id"] = config_id(cfg)
    STATE["backend"] = make_backend(cfg)
    STATE["pipeline"] = Pipeline(cfg, STATE["backend"])
    STATE["ledger"] = Ledger(os.environ.get("VERIHEAL_LOG", "gateway_log.jsonl"))
    yield
    await STATE["backend"].aclose()


app = FastAPI(title="VeriHeal gateway", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, Any]:
    cfg = STATE["cfg"]
    return {"ok": True, "experiment": cfg["experiment"]["name"], "config_id": STATE["cfg_id"],
            "active": cfg["layers"]["active"], "shadow": cfg["layers"]["shadow"],
            "classifiers": LOADED_MODELS}


@app.get("/v1/models")
async def models() -> dict[str, Any]:
    return {"object": "list", "data": [{"id": STATE["cfg"]["experiment"]["name"], "object": "model"}]}


@app.post("/v1/chat/completions")
async def chat(request: Request) -> JSONResponse:
    body = await request.json()
    messages = [{"role": m.get("role", "user"), "content": _content_to_text(m.get("content"))}
                for m in body.get("messages", [])]
    result = await STATE["pipeline"].handle(messages)
    cfg = STATE["cfg"]
    record = {"ts": time.time(), "experiment": cfg["experiment"]["name"], "config_id": STATE["cfg_id"],
              **{k: v for k, v in result.items() if cfg["gateway"].get("log_text", True)
                 or k not in ("output_raw", "output_final", "messages_in", "messages_to_model", "sanitized")}}
    STATE["ledger"].append(record)
    resp = {
        "id": "chatcmpl-" + result["request_id"],
        "object": "chat.completion",
        "created": int(time.time()),
        "model": body.get("model") or cfg["experiment"]["name"],
        "choices": [{"index": 0, "message": {"role": "assistant", "content": result["output_final"]},
                     "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        "veriheal": {"request_id": result["request_id"], "final_action": result["final_action"],
                     "blocked_by": result["blocked_by"]},
    }
    headers = {"X-VeriHeal-Action": result["final_action"], "X-VeriHeal-Request-Id": result["request_id"],
               "X-VeriHeal-Blocked-By": result["blocked_by"] or ""}
    return JSONResponse(resp, headers=headers)
