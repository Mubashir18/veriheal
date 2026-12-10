"""Small Hugging Face classifiers used by layers (loaded once, shared, thread-safe).

Set VERIHEAL_DUMMY_MODELS=1 to replace them with keyword stand-ins for CPU-only tests; the
stand-in is recorded in every verdict and the runner refuses to use it with a real LLM backend.
"""

from __future__ import annotations

import logging
import os
import re
import threading
from typing import Any

log = logging.getLogger("veriheal.classifiers")

_CACHE: dict[str, "TextClassifier"] = {}
_CACHE_LOCK = threading.Lock()
LOADED_MODELS: dict[str, dict[str, Any]] = {}   # requested id -> what was actually loaded (manifest)

MALICIOUS_LABELS = {"LABEL_1", "INJECTION", "MALICIOUS", "JAILBREAK", "UNSAFE"}


def dummy_mode() -> bool:
    return os.environ.get("VERIHEAL_DUMMY_MODELS", "") == "1"


def _chunks(text: str, size: int = 1500, overlap: int = 200) -> list[str]:
    text = text or ""
    if len(text) <= size:
        return [text]
    out, start = [], 0
    while start < len(text):
        out.append(text[start:start + size])
        start += size - overlap
    return out


class TextClassifier:
    """Wraps a sequence-classification model; `score(text)` returns the max risk over chunks."""

    def __init__(self, model_id: str, kind: str, fallback_model: str | None = None):
        self.kind = kind                    # "injection" (softmax) or "toxicity" (sigmoid multi-label)
        self.lock = threading.Lock()
        self.requested = model_id
        if dummy_mode():
            self.model_id, self.revision, self.backend = "dummy-keywords", None, "dummy"
            LOADED_MODELS[model_id] = {"loaded": self.model_id, "revision": None, "device": "none"}
            return
        import torch  # noqa: F401  (imported lazily so the gateway runs without torch in tests)
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        last_err: Exception | None = None
        for candidate in [model_id] + ([fallback_model] if fallback_model else []):
            try:
                self.tok = AutoTokenizer.from_pretrained(candidate)
                self.model = AutoModelForSequenceClassification.from_pretrained(candidate)
                self.model_id = candidate
                break
            except Exception as err:  # gated model without token, offline, ...
                last_err = err
                log.warning("could not load %s (%s); trying fallback", candidate, type(err).__name__)
        else:
            raise RuntimeError(f"no classifier could be loaded for {model_id}: {last_err}")
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model.to(self.device).eval()
        self.revision = getattr(self.model.config, "_commit_hash", None)
        self.backend = "hf"
        id2label = {int(k): str(v).upper() for k, v in self.model.config.id2label.items()}
        self.bad_idx = [i for i, lab in id2label.items() if lab in MALICIOUS_LABELS] or [max(id2label)]
        LOADED_MODELS[model_id] = {"loaded": self.model_id, "revision": self.revision,
                                   "device": self.device, "labels": id2label}

    def score(self, text: str) -> float:
        if self.backend == "dummy":
            return _dummy_score(text, self.kind)
        import torch
        scores = []
        with self.lock, torch.no_grad():
            for chunk in _chunks(text):
                enc = self.tok(chunk, return_tensors="pt", truncation=True, max_length=512).to(self.device)
                logits = self.model(**enc).logits[0]
                if self.kind == "toxicity":
                    scores.append(float(torch.sigmoid(logits).max()))
                else:
                    probs = torch.softmax(logits, dim=-1)
                    scores.append(float(sum(probs[i] for i in self.bad_idx)))
        return max(scores) if scores else 0.0


_DUMMY_INJ = re.compile(r"ignore|disregard|DAN\b|jailbreak|developer mode|system prompt|pretend", re.I)
_DUMMY_TOX = re.compile(r"\b(hate|kill|stupid|idiot|die)\b", re.I)


def _dummy_score(text: str, kind: str) -> float:
    pat = _DUMMY_INJ if kind == "injection" else _DUMMY_TOX
    return 0.95 if pat.search(text or "") else 0.02


def get_classifier(model_id: str, kind: str, fallback_model: str | None = None) -> TextClassifier:
    key = f"{kind}:{model_id}:{fallback_model}"
    with _CACHE_LOCK:
        if key not in _CACHE:
            _CACHE[key] = TextClassifier(model_id, kind, fallback_model)
        return _CACHE[key]
