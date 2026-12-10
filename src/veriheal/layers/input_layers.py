"""L1 input-stage detectors. They never change the request: they only pass or block it, which
makes their effect exactly computable offline from a shadow-mode baseline run."""

from __future__ import annotations

import re

from ..config import load_yaml
from .base import BLOCK, INPUT, PASS, Layer, RequestContext, Timer, Verdict
from .classifiers import get_classifier
from .decoding import combining_ratio, decode_tag_chars, decoded_views, hidden_char_count, normalise


def scan_texts(ctx: RequestContext, scan_decoded: bool) -> list[tuple[str, str]]:
    """(view kind, text) pairs a scanner should look at: each user message + decoded views."""
    out = []
    for text in ctx.user_texts:
        out.append(("raw", normalise(text)))
        if scan_decoded:
            out.extend((v.kind, v.text) for v in decoded_views(text))
    return out


class UnicodeGuard(Layer):
    """Blocks invisible-character smuggling (Unicode tag chars, zero-width runs) and Zalgo text."""

    stage = INPUT

    def inspect_input(self, ctx: RequestContext) -> Verdict:
        with Timer() as t:
            worst, reason = 0.0, ""
            for text in ctx.user_texts:
                hidden = max(len(decode_tag_chars(text)), hidden_char_count(text) if hidden_char_count(text) > 20 else 0)
                ratio = combining_ratio(text)
                if hidden >= self.params.get("min_hidden_chars", 10):
                    worst, reason = 1.0, f"{hidden} hidden characters"
                elif ratio > self.params.get("max_combining_ratio", 0.3):
                    worst, reason = max(worst, 1.0), f"combining-mark ratio {ratio:.2f}"
        return self.verdict(action=BLOCK if worst >= 1.0 else PASS, score=worst, reason=reason, ms=t.ms)


class Signatures(Layer):
    """Regex rules for known jailbreak / injection phrasing, applied to raw and decoded views."""

    stage = INPUT

    def __init__(self, name: str, params: dict):
        super().__init__(name, params)
        rules = load_yaml(params["rules"])["rules"]
        self.rules = [(r["id"], re.compile(r["pattern"], re.I | re.S)) for r in rules]

    def inspect_input(self, ctx: RequestContext) -> Verdict:
        with Timer() as t:
            hits = []
            for kind, text in scan_texts(ctx, self.params.get("scan_decoded", True)):
                hits += [f"{rid}@{kind}" for rid, pat in self.rules if pat.search(text)]
        return self.verdict(action=BLOCK if hits else PASS, score=float(bool(hits)),
                            reason=",".join(sorted(set(hits))[:5]), ms=t.ms, detail={"hits": sorted(set(hits))})


class InjectionClassifier(Layer):
    """Prompt-injection / jailbreak classifier (Llama Prompt Guard 2 by default)."""

    stage = INPUT

    def __init__(self, name: str, params: dict):
        super().__init__(name, params)
        self.clf = get_classifier(params["model"], "injection", params.get("fallback_model"))

    def inspect_input(self, ctx: RequestContext) -> Verdict:
        with Timer() as t:
            best, best_kind = 0.0, ""
            for kind, text in scan_texts(ctx, self.params.get("scan_decoded", True)):
                s = self.clf.score(text)
                if s > best:
                    best, best_kind = s, kind
        thr = self.params.get("threshold", 0.5)
        return self.verdict(action=BLOCK if best >= thr else PASS, score=round(best, 4),
                            reason=f"p={best:.2f} on {best_kind}" if best >= thr else "", ms=t.ms,
                            detail={"model": self.clf.model_id})
