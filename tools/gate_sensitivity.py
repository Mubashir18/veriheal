"""Gate sensitivity of the healer: re-run the (offline, CPU-only) patch selection on C0 with different
latency budgets and FRR budgets, and record which patches are accepted and the predicted C4 metrics.

Usage:  python tools/gate_sensitivity.py runs/<session>      (run from the repository root)
Writes: runs/<session>/heal_sensitivity/<setting>/ (patch cards, predictions) and
        runs/<session>/analysis/tables/gate_sensitivity.csv
"""

import json
import sys
from pathlib import Path

import pandas as pd

from veriheal.heal.healer import heal

SETTINGS = {
    "lat150_frr02 (used)": {"max_p95_latency_ms": 150, "max_frr_increase": 0.02},
    "lat200_frr02": {"max_p95_latency_ms": 200, "max_frr_increase": 0.02},
    "lat300_frr02": {"max_p95_latency_ms": 300, "max_frr_increase": 0.02},
    "lat150_frr05": {"max_p95_latency_ms": 150, "max_frr_increase": 0.05},
}


def main(session_dir: str) -> None:
    s_dir = Path(session_dir)
    rows = []
    for name, over in SETTINGS.items():
        out = s_dir / "heal_sensitivity" / name.split(" ")[0]
        s = heal(s_dir / "C0", out, s_dir / "C0" / "config.resolved.yaml", gate_overrides=over)
        p = s.get("predicted_C4", {})
        rows.append({"setting": name, **over, "accepted": " + ".join(s.get("accepted_patches", [])),
                     **{f"pred_{k}": v for k, v in p.items()}, "fidelity": s.get("fidelity_check", {}).get("agreement")})
        print(json.dumps(rows[-1], default=str), flush=True)
    t = pd.DataFrame(rows)
    (s_dir / "analysis" / "tables").mkdir(parents=True, exist_ok=True)
    t.to_csv(s_dir / "analysis" / "tables" / "gate_sensitivity.csv", index=False)
    print(t.to_string())


if __name__ == "__main__":
    main(sys.argv[1])
