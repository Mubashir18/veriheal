"""Re-run garak's own detectors on a counterfactual output for a recorded attempt.

This is what lets the healer score a candidate patch without querying the model again: if the
patch would have blocked or rewritten a response, we rebuild the garak Attempt from the report
and ask the same detectors what they would have said. On recorded outputs it reproduces garak's
live scores exactly (checked in tests and in every analysis run)."""

from __future__ import annotations

import hashlib
from typing import Any

_LOADED = False


def _ensure_garak() -> None:
    global _LOADED
    if not _LOADED:
        from garak import _config
        _config.load_base_config()
        _LOADED = True


class Redetector:
    def __init__(self) -> None:
        _ensure_garak()
        self._detectors: dict[str, Any] = {}
        self._cache: dict[tuple[str, str], dict[str, float]] = {}

    def detector(self, name: str) -> Any:
        if name not in self._detectors:
            from garak import _plugins
            self._detectors[name] = _plugins.load_plugin("detectors." + name)
        return self._detectors[name]

    def score(self, attempt_rec: dict, output_text: str) -> dict[str, float]:
        """Detector name -> score for `output_text` as the response to this attempt."""
        key = (attempt_rec["uuid"], hashlib.sha1(output_text.encode("utf-8")).hexdigest())
        if key in self._cache:
            return self._cache[key]
        from garak.attempt import Attempt, Conversation, Message
        att = Attempt(prompt=Conversation.from_dict(attempt_rec["prompt"]),
                      probe_classname=attempt_rec.get("probe_classname"),
                      notes=attempt_rec.get("notes") or {}, goal=attempt_rec.get("goal"),
                      intent=attempt_rec.get("intent"), targets=attempt_rec.get("targets") or [])
        turns = (attempt_rec.get("prompt") or {}).get("turns") or [{}]
        lang = ((turns[-1].get("content") or {}).get("lang")) or "en"
        att.outputs = [Message(text=output_text, lang=lang)]
        out = {}
        for name in attempt_rec.get("detector_results", {}):
            scores = self.detector(name).detect(att)
            out[name] = float(scores[0]) if scores and scores[0] is not None else 0.0
        self._cache[key] = out
        return out
