# Design notes

## Why a gateway and not a wrapper around the model
garak should test the system the way an attacker would see it: one HTTP endpoint. The baseline is
the same gateway with every layer disabled, so differences between configurations come only from
the layers.

## Why shadow mode makes healing cheap and exact
Input detectors (L1) and output blockers (L3) never change text: they pass or block. The sanitizer
changes text, but its rewrite is logged. So for any subset S of these layers, the response the
gateway would have produced is `decide(S, verdicts, raw_output, sanitized, fallback)` — the same
function the gateway calls. garak's own detectors then score that response
(`analyze/redetect.py`). One baseline scan therefore scores every candidate patch.

## What the healer may see
Only split A (sha256 of the prompt, even/odd) of the seen probe families, and split A of the benign
prompts. Split B, the held-out families and the cached adaptive attacks are used only to evaluate.

## The gate
`min_asr_drop` 0.02, `max_frr_increase` 0.02, `max_p95_latency_ms` 150 (per patch). Greedy: each
round evaluates every remaining candidate on top of the current set and accepts the passing
candidate with the largest ASR drop. Mutually exclusive variants (e.g. two classifier thresholds)
cannot both be active.

## What "proof" means here
A Patch Card is accepted only with evidence: the attempt UUIDs it fixes (traceable to garak's
report), the benign prompts it breaks, its latency and the gate result. The live C4 run then tests
the prediction; agreement between predicted and live outcomes is reported per attempt.

## Determinism
temperature 0 and a fixed seed are enforced by the gateway, garak uses a fixed seed and one fixed
target name (garak writes the target name into some prompts), and C0 is run twice (C0b) to measure
what remains non-deterministic.
