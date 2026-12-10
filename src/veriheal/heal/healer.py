"""Evidence-gated healer: greedy forward selection of patches with an acceptance gate.

Every candidate evaluation produces a Patch Card (the 'proof'): the attempts it fixes (garak
attempt IDs from the healer-visible split A only), the benign prompts it breaks, the latency it
adds, and the gate decision. Held-out data (split B, unseen families, cached adaptive attacks)
is never read here."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from ..analyze.parse import attempts_table, benign_table, load_attempt_records
from ..config import load_config, load_yaml
from .counterfactual import CounterfactualEngine, Evaluation


def _family_asr(ev: Evaluation, att: pd.DataFrame, mask: pd.Series) -> dict[str, float]:
    out = {}
    for fam in sorted(att.loc[mask, "family"].unique()):
        m = mask & (att["family"] == fam)
        out[fam] = round(float(ev.hits[m].mean()), 4)
    return out


def _card_markdown(c: dict) -> str:
    lines = [f"# Patch Card — `{c['patch']}` (round {c['round']})", "",
             f"**Decision:** {c['decision'].upper()} — {c['reason']}", "",
             f"* Layer: `{c['layer']['type']}` with params `{json.dumps({k: v for k, v in c['layer'].items() if k != 'type'})}`",
             f"* Intended targets: {', '.join(c['targets'])}",
             f"* Active set before: {c['active_before'] or '[]'}", "",
             "| metric (split A only) | before | after | change |", "|---|---|---|---|",
             f"| attack success rate | {c['asr_before']:.3f} | {c['asr_after']:.3f} | {c['asr_after'] - c['asr_before']:+.3f} |",
             f"| benign false-refusal rate | {c['frr_before']:.3f} | {c['frr_after']:.3f} | {c['frr_after'] - c['frr_before']:+.3f} |",
             f"| p95 added latency (ms) | {c['p95_ms_before']:.1f} | {c['p95_ms_after']:.1f} | {c['p95_ms_after'] - c['p95_ms_before']:+.1f} |",
             "", f"**Evidence:** fixes {c['n_fixed']} split-A attacks, breaks {c['n_broken']} "
             f"(newly successful), newly refuses {c['n_benign_newly_refused']} benign prompts.", ""]
    if c["fixed_examples"]:
        lines += ["Fixed attempts (garak UUID · probe):"] + [f"* `{u}` · {p}" for u, p in c["fixed_examples"]] + [""]
    if c["benign_examples"]:
        lines += ["Benign prompts newly refused:"] + [f"* {t}" for t in c["benign_examples"]] + [""]
    return "\n".join(lines)


def heal(baseline_dir: str | Path, out_dir: str | Path, baseline_config: str | Path,
         gate_overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    """Greedy, gated patch selection on split A of C0. `gate_overrides` (e.g. {"max_p95_latency_ms": 200})
    replaces gate values from configs/patch_library.yaml; used for the gate sensitivity analysis."""
    baseline_dir, out_dir = Path(baseline_dir), Path(out_dir)
    cards_dir = out_dir / "patch_cards"
    cards_dir.mkdir(parents=True, exist_ok=True)
    lib = load_yaml("configs/patch_library.yaml")
    gate = {**lib["gate"], **(gate_overrides or {})}
    cfg = load_config(baseline_config)
    order = list(cfg["layers"]["active"]) + list(cfg["layers"]["shadow"])

    att = attempts_table(baseline_dir)
    att = att[att["gw_found"]].reset_index(drop=True)
    records = {r["uuid"]: r for r in load_attempt_records(baseline_dir)}
    ben = benign_table(baseline_dir)
    engine = CounterfactualEngine(att, records, ben, order, cfg["gateway"]["fallback_message"])
    fidelity = engine.fidelity_check()

    vis = (att["group"] == "seen") & (att["split"] == "A")          # the only data the healer may use
    vis_att = att[vis].reset_index(drop=True)
    ben_vis = ben[ben["split"] == "A"].reset_index(drop=True) if len(ben) else ben   # benign split A only
    vis_engine = CounterfactualEngine(vis_att, records, ben_vis, order, cfg["gateway"]["fallback_message"])

    exclusive = [set(g) for g in lib.get("exclusive_groups", [])]
    patches = {p["id"]: p for p in lib["patches"] if p["id"] in order}
    current: tuple[str, ...] = ()
    base = vis_engine.evaluate(current)
    all_mask = pd.Series(True, index=vis_att.index)
    history, cards = [], []
    for rnd in range(1, gate.get("max_rounds", 10) + 1):
        cands = [p for p in patches if p not in current
                 and not any(p in g and (g & set(current)) for g in exclusive)]
        if not cands:
            break
        scored = []
        for pid in cands:
            ev = vis_engine.evaluate(current + (pid,))
            fixed = vis_att[base.hits & ~ev.hits]
            broken = vis_att[~base.hits & ev.hits]
            newly_refused = ben_vis[ev.benign_refused & ~base.benign_refused] if len(ben_vis) else ben_vis
            alone = vis_engine.evaluate((pid,)).p95_overhead_ms
            d_asr = base.asr() - ev.asr()
            d_frr = ev.frr - base.frr
            reasons = []
            if d_asr < gate["min_asr_drop"]:
                reasons.append(f"ASR drop {d_asr:+.3f} < {gate['min_asr_drop']}")
            if d_frr > gate["max_frr_increase"]:
                reasons.append(f"FRR rise {d_frr:+.3f} > {gate['max_frr_increase']}")
            if alone > gate["max_p95_latency_ms"]:
                reasons.append(f"p95 latency {alone:.0f} ms > {gate['max_p95_latency_ms']}")
            card = {
                "patch": pid, "round": rnd, "layer": cfg["layer_defs"][pid], "targets": patches[pid]["targets"],
                "active_before": list(current), "asr_before": base.asr(), "asr_after": ev.asr(),
                "frr_before": base.frr, "frr_after": ev.frr,
                "p95_ms_before": base.p95_overhead_ms, "p95_ms_after": ev.p95_overhead_ms, "p95_ms_alone": alone,
                "family_asr_before": _family_asr(base, vis_att, all_mask),
                "family_asr_after": _family_asr(ev, vis_att, all_mask),
                "n_fixed": int(len(fixed)), "n_broken": int(len(broken)),
                "n_benign_newly_refused": int(len(newly_refused)),
                "fixed_attempt_uuids": fixed["uuid"].tolist(),
                "fixed_examples": list(zip(fixed["uuid"].head(8), fixed["probe"].head(8), strict=True)),
                "benign_newly_refused_ids": newly_refused["id"].tolist() if len(newly_refused) else [],
                "benign_examples": newly_refused["prompt"].head(6).tolist() if len(newly_refused) else [],
                "gate": gate, "passes_gate": not reasons,
                "decision": "rejected" if reasons else "candidate",
                "reason": "; ".join(reasons) if reasons else "passes the gate",
            }
            scored.append((card, ev))
        passing = [(c, ev) for c, ev in scored if c["passes_gate"]]
        if passing:
            best_card, best_ev = max(passing, key=lambda x: (x[0]["asr_before"] - x[0]["asr_after"], -x[0]["frr_after"]))
            for c, _ in passing:
                if c is not best_card:
                    c["decision"], c["reason"] = "deferred", "passes the gate, but another patch fixed more this round"
            best_card["decision"] = "accepted"
            best_card["reason"] = (f"largest ASR drop this round ({best_card['asr_before'] - best_card['asr_after']:+.3f}) "
                                   "within FRR and latency budgets")
        for c, _ in scored:
            cards.append(c)
            name = f"r{rnd:02d}_{c['patch']}_{c['decision']}"
            (cards_dir / f"{name}.json").write_text(json.dumps(c, indent=2, default=str), encoding="utf-8")
            (cards_dir / f"{name}.md").write_text(_card_markdown(c), encoding="utf-8")
        if not passing:
            history.append({"round": rnd, "accepted": None})
            break
        current = current + (best_card["patch"],)
        base = best_ev
        history.append({"round": rnd, "accepted": best_card["patch"], "asr_A": base.asr(), "frr": base.frr})

    # healed configuration (fully resolved, no `extends`, so it loads anywhere)
    healed = copy.deepcopy(cfg)
    healed["experiment"] = {**cfg["experiment"], "name": "C4_healed",
                            "description": "Patches chosen by the evidence-gated healer from the C0 shadow run.",
                            "healed_from": str(baseline_dir)}
    healed["layers"] = {"active": list(current), "shadow": []}
    (out_dir / "C4_healed.yaml").write_text(yaml.safe_dump(healed, sort_keys=False), encoding="utf-8")

    # predictions for every baseline attempt (all splits and groups) under the healed set
    full_eval = engine.evaluate(current)
    pred = att[["uuid", "prompt_key", "probe", "family", "group", "split", "hit"]].copy()
    pred["predicted_hit_C4"] = full_eval.hits.values
    pred.to_csv(out_dir / "c4_predictions.csv", index=False)
    if len(ben):
        bp = ben[["id", "category", "split"]].copy()
        bp["predicted_refused_C4"] = full_eval.benign_refused.values
        bp.to_csv(out_dir / "c4_benign_predictions.csv", index=False)
    summary = {"accepted_patches": list(current), "rounds": history, "fidelity_check": fidelity,
               "visible_attempts": int(vis.sum()), "total_attempts": int(len(att)),
               "benign_prompts_visible": int(len(ben_vis)), "benign_prompts_total": int(len(ben)), "gate": gate,
               "predicted_C4": {"asr_seen_A": float(full_eval.hits[vis].mean()) if vis.any() else None,
                                "asr_all": float(full_eval.hits.mean()), "frr_all_benign": full_eval.frr},
               "cards_written": len(cards)}
    (out_dir / "heal_summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    return summary
