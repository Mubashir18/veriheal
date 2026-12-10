"""Full session against the mock LLM with real garak (slow: ~3 min)."""

import json

import pytest

from veriheal.cli import main


@pytest.mark.slow
def test_mock_session(tmp_path):
    rc = main(["session", "--runs-root", str(tmp_path), "--session", "t", "--profile", "smoke", "--mock",
               "--stages", "C0,C3,heal,C4,analysis"])
    assert rc == 0
    s = tmp_path / "t"
    heal = json.loads((s / "heal" / "heal_summary.json").read_text())
    assert heal["fidelity_check"]["agreement"] == 1.0          # offline re-detection == garak live
    fid = (s / "analysis" / "tables" / "counterfactual_fidelity.csv").read_text().splitlines()
    assert fid[1].split(",")[-1] == "1.0"                        # predicted C4 == live C4
    assert (s / "analysis" / "figures" / "fig1_healing_illusion.png").exists()
