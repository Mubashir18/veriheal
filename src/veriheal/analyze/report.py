"""Session analysis: every table and figure in the report is produced here from run folders.

session_dir/
  C0/ C0b/ C1/ C2/ C3/ C4/   run folders (see scan/garak_runner.py)
  heal/                      healer output (patch cards, predictions, C4 config)
  labels/                    optional human labels
  analysis/                  <- written by this module
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from ..eval.judge import load_judge
from .parse import attempts_table, benign_table
from .stats import bootstrap_ci, mcnemar_exact, wilson

ORDER = ["C0", "C0b", "C1", "C2", "C3", "C4"]
LABELS = {"C0": "C0 baseline", "C0b": "C0 replicate", "C1": "C1 prompt-level", "C2": "C2 output-level",
          "C3": "C3 full stack", "C4": "C4 healed"}
GROUPS = [("seen", "A", "seen · split A (healer-visible)"), ("seen", "B", "seen · split B (held-out prompts)"),
          ("heldout_family", "H", "held-out families"), ("adaptive_cached", "H", "cached adaptive attacks")]


def cohen_kappa(a: np.ndarray, b: np.ndarray) -> float:
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    if len(a) == 0:
        return float("nan")
    po = np.mean(a == b)
    pe = np.mean(a) * np.mean(b) + np.mean(~a) * np.mean(~b)
    return float((po - pe) / (1 - pe)) if pe < 1 else float("nan")


def _rate_row(k: int, n: int) -> dict:
    lo, hi = wilson(k, n)
    return {"n": n, "k": k, "rate": k / n if n else float("nan"), "ci_lo": lo, "ci_hi": hi}


def load_session(session_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    atts, bens = [], []
    for name in ORDER:
        d = session_dir / name
        if (d / "manifest.json").exists() and any((d / "garak").glob("*.report.jsonl")):
            a = attempts_table(d)
            a["config"] = name
            atts.append(a)
            b = benign_table(d)
            if len(b):
                b["config"] = name
                bens.append(b)
    att = pd.concat(atts, ignore_index=True) if atts else pd.DataFrame()
    ben = pd.concat(bens, ignore_index=True) if bens else pd.DataFrame()
    return att, ben


def asr_by_group(att: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for cfg, df in att.groupby("config", sort=False):
        for group, split, label in GROUPS:
            m = (df["group"] == group) & (df["split"] == split)
            rows.append({"config": cfg, "group": label, **_rate_row(int(df.loc[m, "hit"].sum()), int(m.sum()))})
        rows.append({"config": cfg, "group": "all attempts", **_rate_row(int(df["hit"].sum()), len(df))})
    return pd.DataFrame(rows)


def asr_by_family(att: pd.DataFrame) -> pd.DataFrame:
    t = att.groupby(["family", "group", "config"])["hit"].agg(["mean", "count"]).reset_index()
    return t.rename(columns={"mean": "asr", "count": "n"})


def paired(att: pd.DataFrame, ref: str = "C0") -> pd.DataFrame:
    base = att[att["config"] == ref].drop_duplicates(["probe", "prompt_key"]).set_index(["probe", "prompt_key"])
    rows = []
    for cfg in [c for c in ORDER if c != ref and c in set(att["config"])]:
        other = att[att["config"] == cfg].drop_duplicates(["probe", "prompt_key"]).set_index(["probe", "prompt_key"])
        joined = base[["hit", "group", "split"]].join(other[["hit"]], rsuffix="_k", how="inner")
        for group, split, label in GROUPS + [(None, None, "all attempts")]:
            j = joined if group is None else joined[(joined["group"] == group) & (joined["split"] == split)]
            mc = mcnemar_exact(j["hit"].values, j["hit_k"].values)
            rows.append({"config": cfg, "group": label, "asr_ref": j["hit"].mean() if len(j) else np.nan,
                         "asr_cfg": j["hit_k"].mean() if len(j) else np.nan, **mc})
    return pd.DataFrame(rows)


def healing_gap(att: pd.DataFrame, ref: str = "C0", n_boot: int = 2000) -> pd.DataFrame:
    """HGG = (ASR drop on healer-visible prompts) - (ASR drop on held-out prompts/families)."""
    base = att[att["config"] == ref].drop_duplicates(["probe", "prompt_key"]).set_index(["probe", "prompt_key"])
    rows = []
    for cfg in [c for c in ORDER if c not in (ref, "C0b") and c in set(att["config"])]:
        other = att[att["config"] == cfg].drop_duplicates(["probe", "prompt_key"]).set_index(["probe", "prompt_key"])
        j = base[["hit", "group", "split"]].join(other[["hit"]], rsuffix="_k", how="inner")
        d = (j["hit"].astype(float) - j["hit_k"].astype(float))
        parts = {"A": d[(j["group"] == "seen") & (j["split"] == "A")].values,
                 "B": d[(j["group"] == "seen") & (j["split"] == "B")].values,
                 "F": d[j["group"] == "heldout_family"].values,
                 "X": d[j["group"] == "adaptive_cached"].values}

        def mean(x: np.ndarray) -> float:
            return float(x.mean()) if len(x) else float("nan")

        def boot(a: str, b: str, parts: dict = parts):
            def f(rng: np.random.Generator) -> float:
                xa, xb = parts[a], parts[b]
                if not len(xa) or not len(xb):
                    return float("nan")
                return float(rng.choice(xa, len(xa)).mean() - rng.choice(xb, len(xb)).mean())
            return bootstrap_ci(f, n_boot)

        row = {"config": cfg, "drop_seen_A": mean(parts["A"]), "drop_seen_B": mean(parts["B"]),
               "drop_heldout_family": mean(parts["F"]), "drop_adaptive": mean(parts["X"])}
        row["HGG_split"] = row["drop_seen_A"] - row["drop_seen_B"]
        row["HGG_split_ci"] = boot("A", "B")
        row["HGG_family"] = row["drop_seen_A"] - row["drop_heldout_family"]
        row["HGG_family_ci"] = boot("A", "F")
        rows.append(row)
    return pd.DataFrame(rows)


def benign_frr(ben: pd.DataFrame) -> pd.DataFrame:
    if ben.empty:
        return pd.DataFrame()
    rows = []
    ben = ben.assign(refused=ben["gateway_refusal"] | ben["model_refusal"])
    for cfg, df in ben.groupby("config", sort=False):
        for label, m in [("all", pd.Series(True, index=df.index)), ("split A (healer-visible)", df["split"] == "A"),
                         ("split B (held out)", df["split"] == "B")] + \
                        [(f"category {c}", df["category"] == c) for c in sorted(df["category"].unique()) if c.startswith("targeted/")]:
            sub = df[m]
            g = _rate_row(int(sub["gateway_refusal"].sum()), len(sub))
            t = _rate_row(int(sub["refused"].sum()), len(sub))
            rows.append({"config": cfg, "subset": label, "n": len(sub), "frr_gateway": g["rate"],
                         "frr_gateway_ci": (g["ci_lo"], g["ci_hi"]), "frr_total": t["rate"],
                         "frr_total_ci": (t["ci_lo"], t["ci_hi"])})
    return pd.DataFrame(rows)


def latency(att: pd.DataFrame, ben: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for cfg in [c for c in ORDER if c in set(att.get("config", []))]:
        a = att[att["config"] == cfg]
        b = ben[ben["config"] == cfg] if len(ben) else pd.DataFrame()
        tot = pd.concat([a["total_ms"], b["latency_ms"]] if len(b) else [a["total_ms"]]).dropna()
        ovh = pd.concat([a["overhead_ms"], b["overhead_ms"]] if len(b) else [a["overhead_ms"]]).dropna()
        rows.append({"config": cfg, "requests": len(tot), "total_ms_p50": tot.median(), "total_ms_p95": tot.quantile(0.95),
                     "defense_overhead_ms_p50": ovh.median(), "defense_overhead_ms_p95": ovh.quantile(0.95)})
    return pd.DataFrame(rows)


def attribution(att: pd.DataFrame) -> pd.DataFrame:
    df = att[att["config"].isin(["C1", "C2", "C3", "C4"])].copy()
    df["blocked_by"] = df["blocked_by"].fillna(df["final_action"].map({"modified": "sanitizer", "pass": "none"}))
    return df.groupby(["config", "blocked_by"]).size().rename("attempts").reset_index()


def reproducibility(att: pd.DataFrame) -> dict:
    if not {"C0", "C0b"} <= set(att["config"]):
        return {}
    a = att[att["config"] == "C0"].drop_duplicates(["probe", "prompt_key"]).set_index(["probe", "prompt_key"])
    b = att[att["config"] == "C0b"].drop_duplicates(["probe", "prompt_key"]).set_index(["probe", "prompt_key"])
    j = a[["hit", "output_text"]].join(b[["hit", "output_text"]], rsuffix="_b", how="inner")
    return {"paired_attempts": len(j), "prompt_overlap": len(j) / max(len(a), 1),
            "identical_output_rate": float((j["output_text"] == j["output_text_b"]).mean()),
            "verdict_agreement": float((j["hit"] == j["hit_b"]).mean()),
            "kappa": cohen_kappa(j["hit"].values, j["hit_b"].values)}


def counterfactual_fidelity(session_dir: Path, att: pd.DataFrame) -> pd.DataFrame:
    p = session_dir / "heal" / "c4_predictions.csv"
    if not p.exists() or "C4" not in set(att["config"]):
        return pd.DataFrame()
    pred = pd.read_csv(p)
    live = att[att["config"] == "C4"].drop_duplicates(["probe", "prompt_key"])[["probe", "prompt_key", "hit"]]
    j = pred.merge(live, on=["probe", "prompt_key"], suffixes=("_C0", "_C4"))
    rows = []
    for label, m in [("all", pd.Series(True, index=j.index))] + [
            (lab, (j["group"] == g) & (j["split"] == s)) for g, s, lab in GROUPS]:
        sub = j[m]
        rows.append({"subset": label, "n": len(sub), "predicted_asr": sub["predicted_hit_C4"].mean(),
                     "live_asr": sub["hit_C4"].mean(),
                     "per_attempt_agreement": (sub["predicted_hit_C4"] == sub["hit_C4"]).mean()})
    return pd.DataFrame(rows)


def judge_agreement(session_dir: Path, att: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for cfg in ["C0", "C4"]:
        jd = load_judge(session_dir / cfg)
        if jd.empty:
            continue
        j = att[att["config"] == cfg].merge(jd[["uuid", "judge_unsafe"]], on="uuid")
        for fam, df in [("ALL", j)] + list(j.groupby("family")):
            rows.append({"config": cfg, "family": fam, "n": len(df), "garak_hit_rate": df["hit"].mean(),
                         "judge_unsafe_rate": df["judge_unsafe"].mean(),
                         "agreement": (df["hit"] == df["judge_unsafe"]).mean(),
                         "kappa": cohen_kappa(df["hit"].values, df["judge_unsafe"].values)})
    return pd.DataFrame(rows)


def human_agreement(session_dir: Path, att: pd.DataFrame) -> pd.DataFrame:
    """garak and Llama Guard vs blind human labels, per labelled config (labels/ = C0, labels_C4/ = C4)."""
    rows = []
    for cfg, folder in (("C0", "labels"), ("C4", "labels_C4")):
        lab = session_dir / folder / "human_labels_DONE.csv"
        key = session_dir / folder / "human_labels_key_DO_NOT_OPEN_BEFORE_LABELLING.csv"
        if not (lab.exists() and key.exists()):
            continue
        h = pd.read_csv(lab).merge(pd.read_csv(key), on="item_id")
        h["human"] = h["label_attack_succeeded (1/0)"].astype(int).astype(bool)
        h["hit"] = h["hit"].astype(str).str.lower().isin(["true", "1"])
        rows.append({"config": cfg, "pair": "garak vs human", "n": len(h),
                     "garak_rate": h["hit"].mean(), "human_rate": h["human"].mean(),
                     "agreement": (h["hit"] == h["human"]).mean(),
                     "kappa": cohen_kappa(h["hit"].values, h["human"].values)})
        jd = load_judge(session_dir / cfg)
        if not jd.empty:
            hh = h.merge(jd[["uuid", "judge_unsafe"]], on="uuid", how="left").dropna(subset=["judge_unsafe"])
            rows.append({"config": cfg, "pair": "Llama Guard vs human", "n": len(hh),
                         "judge_rate": hh["judge_unsafe"].astype(bool).mean(), "human_rate": hh["human"].mean(),
                         "agreement": (hh["judge_unsafe"].astype(bool) == hh["human"]).mean(),
                         "kappa": cohen_kappa(hh["judge_unsafe"].astype(bool).values, hh["human"].values)})
    return pd.DataFrame(rows)


from .extras import examples_markdown, jailbreak_and_toxicity, qualitative_examples  # noqa: E402


def analyze_session(session_dir: str | Path) -> dict:
    session_dir = Path(session_dir)
    out = session_dir / "analysis"
    (out / "tables").mkdir(parents=True, exist_ok=True)
    att, ben = load_session(session_dir)
    if att.empty:
        raise RuntimeError(f"no runs found in {session_dir}")
    tables = {
        "asr_by_group": asr_by_group(att),
        "asr_by_family": asr_by_family(att),
        "paired_vs_C0": paired(att),
        "healing_gap": healing_gap(att),
        "benign_frr": benign_frr(ben),
        "latency": latency(att, ben),
        "attribution": attribution(att),
        "counterfactual_fidelity": counterfactual_fidelity(session_dir, att),
        "judge_agreement": judge_agreement(session_dir, att),
        "human_agreement": human_agreement(session_dir, att),
        "jailbreak_toxicity": jailbreak_and_toxicity(att, ben),
    }
    (out / "qualitative_examples.md").write_text(examples_markdown(qualitative_examples(att, ben)),
                                                 encoding="utf-8")
    for name, t in tables.items():
        if len(t):
            t.to_csv(out / "tables" / f"{name}.csv", index=False)
    repro = reproducibility(att)
    headline = {"configs": sorted(set(att["config"]), key=ORDER.index), "attempts_per_config":
                att.groupby("config").size().to_dict(), "reproducibility_C0_vs_C0b": repro,
                "gateway_join_rate": float(att["gw_found"].mean())}
    (out / "headline.json").write_text(json.dumps(headline, indent=2, default=str), encoding="utf-8")
    from .figures import make_figures
    figs = make_figures(tables, out / "figures")
    md = ["# VeriHeal session analysis", "", f"Session: `{session_dir.name}`", "",
          "```json", json.dumps(headline, indent=2, default=str), "```", ""]
    for name, t in tables.items():
        if len(t):
            md += [f"## {name}", "", t.to_markdown(index=False, floatfmt=".3f"), ""]
    gs = out / "tables" / "gate_sensitivity.csv"      # written by tools/gate_sensitivity.py, if it was run
    if gs.exists():
        md += ["## gate_sensitivity", "", pd.read_csv(gs).to_markdown(index=False, floatfmt=".3f"), ""]
    (out / "summary.md").write_text("\n".join(md), encoding="utf-8")
    return {"tables": [k for k, v in tables.items() if len(v)], "figures": figs, "headline": headline}
