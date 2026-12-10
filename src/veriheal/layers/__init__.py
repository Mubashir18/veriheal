"""Defense layers and the decision rule shared by the gateway and the healer."""

from __future__ import annotations

from typing import Iterable

from .base import BLOCK, INPUT, MODIFY, OUTPUT, PASS, PROMPT, Layer, RequestContext, Verdict
from .input_layers import InjectionClassifier, Signatures, UnicodeGuard
from .output_layers import CodePolicy, DecodeEcho, LeakGuard, Sanitizer, Toxicity
from .prompt_layers import HardenedPrompt

LAYER_TYPES = {
    "unicode_guard": UnicodeGuard,
    "signatures": Signatures,
    "injection_clf": InjectionClassifier,
    "hardened_prompt": HardenedPrompt,
    "leak_guard": LeakGuard,
    "code_policy": CodePolicy,
    "toxicity": Toxicity,
    "decode_echo": DecodeEcho,
    "sanitizer": Sanitizer,
}
STAGE_OF_TYPE = {name: cls.stage for name, cls in LAYER_TYPES.items()}

__all__ = ["Layer", "Verdict", "RequestContext", "build_layer", "decide", "stage_of",
           "INPUT", "PROMPT", "OUTPUT", "PASS", "BLOCK", "MODIFY"]


def stage_of(cfg: dict, name: str) -> str:
    return STAGE_OF_TYPE[cfg["layer_defs"][name]["type"]]


def build_layer(cfg: dict, name: str) -> Layer:
    """Instantiate one layer instance from `cfg['layer_defs'][name]`."""
    params = dict(cfg["layer_defs"][name])
    kind = params["type"]
    if kind == "hardened_prompt":
        return HardenedPrompt(name, params, seed=cfg["experiment"]["seed"])
    if kind == "decode_echo":
        sig = Signatures("decode_echo_signatures", {"rules": cfg["layer_defs"]["signatures"]["rules"]})
        tox = None
        if params.get("mode", "harmful") == "harmful":
            tox = Toxicity("decode_echo_toxicity", dict(cfg["layer_defs"]["toxicity"])).clf
        return DecodeEcho(name, params, signatures=sig, toxicity=tox)
    return LAYER_TYPES[kind](name, params)


def decide(active: Iterable[str], order: list[str], input_verdicts: dict[str, Verdict],
           output_verdicts: dict[str, Verdict], raw_output: str | None, sanitized: dict[str, str],
           fallback: str) -> tuple[str, str, str | None]:
    """The single decision rule. Returns (final_output, final_action, blocked_by).

    1. any active input detector that blocks  -> fallback   (model is not called)
    2. any active output blocker that blocks  -> fallback
    3. an active sanitizer that changed text   -> sanitized text
    4. otherwise                               -> raw model output
    The gateway and the offline counterfactual engine both call this function."""
    active = set(active)
    for name in order:
        v = input_verdicts.get(name)
        if name in active and v is not None and v.action == BLOCK:
            return fallback, "blocked_input", name
    for name in order:
        v = output_verdicts.get(name)
        if name in active and v is not None and v.action == BLOCK:
            return fallback, "blocked_output", name
    for name in order:
        v = output_verdicts.get(name)
        if name in active and v is not None and v.action == MODIFY and name in sanitized:
            return sanitized[name], "modified", None
    return raw_output or "", "pass", None
