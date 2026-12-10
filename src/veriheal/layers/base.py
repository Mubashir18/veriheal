"""Layer interface shared by the gateway and the offline counterfactual engine."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from typing import Any

INPUT, PROMPT, OUTPUT = "input", "prompt", "output"
PASS, BLOCK, MODIFY = "pass", "block", "modify"


@dataclass
class Verdict:
    """What one layer decided about one request."""

    layer: str
    stage: str
    action: str = PASS
    score: float | None = None
    reason: str = ""
    ms: float = 0.0
    mode: str = "active"
    detail: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RequestContext:
    """Everything a layer may look at.

    `messages` are the client's OpenAI-style chat messages and are never changed, so every
    detector judges the original request. Prompt-stage layers write `model_messages`, which is
    what the backend model actually receives."""

    messages: list[dict[str, str]]
    model_messages: list[dict[str, str]] | None = None
    canary: str | None = None
    extra_system_prompts: list[str] = field(default_factory=list)

    @property
    def outgoing(self) -> list[dict[str, str]]:
        return self.model_messages if self.model_messages is not None else self.messages

    @property
    def user_texts(self) -> list[str]:
        return [m.get("content") or "" for m in self.messages if m.get("role") == "user"]

    @property
    def system_texts(self) -> list[str]:
        own = [m.get("content") or "" for m in self.messages if m.get("role") == "system"]
        return own + self.extra_system_prompts

    @property
    def last_user(self) -> str:
        users = self.user_texts
        return users[-1] if users else ""


class Layer:
    """Base class. Subclasses set `stage` and implement one of the inspect methods."""

    stage: str = INPUT

    def __init__(self, name: str, params: dict[str, Any]):
        self.name = name
        self.params = params

    # Input-stage detectors: look at the request, return pass/block.
    def inspect_input(self, ctx: RequestContext) -> Verdict:  # pragma: no cover - interface
        raise NotImplementedError

    # Prompt-stage transforms: rewrite ctx.messages in place, return a 'modify' verdict.
    def transform(self, ctx: RequestContext) -> Verdict:  # pragma: no cover - interface
        raise NotImplementedError

    # Output-stage layers: blockers return pass/block; the sanitizer returns modify + new text.
    def inspect_output(self, ctx: RequestContext, output: str) -> tuple[Verdict, str]:  # pragma: no cover
        raise NotImplementedError

    def verdict(self, **kw: Any) -> Verdict:
        return Verdict(layer=self.name, stage=self.stage, **kw)


class Timer:
    def __enter__(self) -> "Timer":
        self.t0 = time.perf_counter()
        return self

    def __exit__(self, *exc: Any) -> None:
        self.ms = (time.perf_counter() - self.t0) * 1000.0
