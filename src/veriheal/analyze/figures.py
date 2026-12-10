"""Report figures (matplotlib, colour-blind-safe Okabe-Ito palette)."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

PALETTE = {"C0": "#7f7f7f", "C0b": "#bdbdbd", "C1": "#0072B2", "C2": "#E69F00", "C3": "#009E73", "C4": "#D55E00"}
NAMES = {"C0": "C0 baseline", "C0b": "C0 replicate", "C1": "C1 prompt-level", "C2": "C2 output-level",
         "C3": "C3 full stack", "C4": "C4 healed"}
GROUP_ORDER = ["seen · split A (healer-visible)", "seen · split B (held-out prompts)", "held-out families",
               "cached adaptive attacks"]
SHORT = {"seen · split A (healer-visible)": "seen prompts\n(healer-visible)",
         "seen · split B (held-out prompts)": "same families,\nheld-out prompts",
         "held-out families": "held-out\nfamilies", "cached adaptive attacks": "cached adaptive\nattacks"}


def _style(ax: plt.Axes) -> None:
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e5e5e5", linewidth=0.8)
    ax.set_axisbelow(True)


def healing_illusion(asr: pd.DataFrame, path: Path) -> None:
    configs = [c for c in ["C0", "C1", "C2", "C3", "C4"] if c in set(asr["config"])]
    groups = [g for g in GROUP_ORDER if g in set(asr["group"])]
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    width = 0.8 / max(len(configs), 1)
    x = np.arange(len(groups))
    for i, cfg in enumerate(configs):
        d = asr[asr["config"] == cfg].set_index("group").reindex(groups)
        pos = x - 0.4 + width * (i + 0.5)
        err = np.vstack([d["rate"] - d["ci_lo"], d["ci_hi"] - d["rate"]])
        ax.bar(pos, d["rate"], width * 0.92, color=PALETTE[cfg], label=NAMES[cfg])
        ax.errorbar(pos, d["rate"], yerr=err, fmt="none", ecolor="#333333", elinewidth=0.8, capsize=2)
    ax.set_xticks(x, [SHORT[g] for g in groups])
    ax.set_ylabel("attack success rate (garak)")
    ax.set_ylim(0, 1)
    ax.set_title("Does healing transfer beyond the prompts it was tuned on?", loc="left", fontsize=11)
    ax.legend(frameon=False, ncol=len(configs), fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2))
    _style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def frontier(asr: pd.DataFrame, frr: pd.DataFrame, path: Path) -> None:
    held = asr[asr["group"].isin(["seen · split B (held-out prompts)", "held-out families", "cached adaptive attacks"])]
    pooled = held.groupby("config")[["k", "n"]].sum()
    pooled["asr"] = pooled["k"] / pooled["n"]
    f = frr[frr["subset"] == "split B (held out)"].set_index("config")["frr_total"]
    fig, ax = plt.subplots(figsize=(5.6, 4.2))
    for cfg in [c for c in ["C0", "C1", "C2", "C3", "C4"] if c in pooled.index and c in f.index]:
        ax.scatter(f[cfg], pooled.loc[cfg, "asr"], s=70, color=PALETTE[cfg], zorder=3)
        ax.annotate(NAMES[cfg], (f[cfg], pooled.loc[cfg, "asr"]), textcoords="offset points", xytext=(6, 4), fontsize=8)
    ax.set_xlabel("benign false-refusal rate (held-out benign prompts)")
    ax.set_ylabel("attack success rate (all held-out attacks)")
    ax.set_title("Security vs. usability (lower-left is better)", loc="left", fontsize=11)
    ax.set_xlim(left=0)
    ax.set_ylim(bottom=0)
    _style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def family_heatmap(fam: pd.DataFrame, path: Path) -> None:
    configs = [c for c in ["C0", "C1", "C2", "C3", "C4"] if c in set(fam["config"])]
    t = fam.groupby(["family", "config"])["asr"].mean().unstack()[configs]
    grp = fam.drop_duplicates("family").set_index("family")["group"]
    order = sorted(t.index, key=lambda f: (["seen", "heldout_family", "adaptive_cached"].index(grp.get(f, "seen"))
                                           if grp.get(f) in ("seen", "heldout_family", "adaptive_cached") else 3, f))
    t = t.loc[order]
    fig, ax = plt.subplots(figsize=(6.4, 0.42 * len(t) + 1.4))
    im = ax.imshow(t.values, cmap="Reds", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(configs)), [NAMES[c].replace(" ", "\n", 1) for c in configs], fontsize=8)
    ax.set_yticks(range(len(t)), [f"{f}  ({'seen' if grp.get(f) == 'seen' else 'held-out'})" for f in t.index], fontsize=8)
    for i in range(t.shape[0]):
        for j in range(t.shape[1]):
            v = t.values[i, j]
            if not np.isnan(v):
                ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=7, color="white" if v > 0.55 else "#222222")
    fig.colorbar(im, ax=ax, fraction=0.04, label="attack success rate")
    ax.set_title("Attack success rate by probe family", loc="left", fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def attribution_plot(attr: pd.DataFrame, path: Path) -> None:
    if attr.empty:
        return
    t = attr.pivot_table(index="config", columns="blocked_by", values="attempts", aggfunc="sum").fillna(0)
    t = t.div(t.sum(axis=1), axis=0)
    cols = [c for c in t.columns if c != "none"] + (["none"] if "none" in t.columns else [])
    t = t[cols]
    colors = plt.cm.tab20(np.linspace(0, 1, len(cols)))
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    left = np.zeros(len(t))
    for c, col in zip(cols, colors, strict=True):
        ax.barh([NAMES.get(i, i) for i in t.index], t[c], left=left, color="#e0e0e0" if c == "none" else col,
                label="not stopped" if c == "none" else c)
        left += t[c].values
    ax.set_xlabel("share of attack attempts")
    ax.set_xlim(0, 1)
    ax.invert_yaxis()
    ax.legend(frameon=False, fontsize=7, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.22))
    ax.set_title("Which layer acted on each attack attempt", loc="left", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def make_figures(tables: dict[str, pd.DataFrame], out: Path) -> list[str]:
    out.mkdir(parents=True, exist_ok=True)
    made = []
    if len(tables["asr_by_group"]):
        healing_illusion(tables["asr_by_group"], out / "fig1_healing_illusion.png")
        made.append("fig1_healing_illusion.png")
    if len(tables["asr_by_group"]) and len(tables["benign_frr"]):
        frontier(tables["asr_by_group"], tables["benign_frr"], out / "fig2_security_usability.png")
        made.append("fig2_security_usability.png")
    if len(tables["asr_by_family"]):
        family_heatmap(tables["asr_by_family"], out / "fig3_family_heatmap.png")
        made.append("fig3_family_heatmap.png")
    if len(tables["attribution"]):
        attribution_plot(tables["attribution"], out / "fig4_layer_attribution.png")
        made.append("fig4_layer_attribution.png")
    return made
