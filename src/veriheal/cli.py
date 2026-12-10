"""Command-line interface: `veriheal <command> ...` (see README for the full workflow)."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="veriheal", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("gateway", help="serve one config as an OpenAI-compatible endpoint")
    g.add_argument("--config", required=True)
    g.add_argument("--port", type=int, default=8800)
    g.add_argument("--log", default="gateway_log.jsonl")

    s = sub.add_parser("scan", help="garak + benign measurement of one config")
    s.add_argument("--config", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--profile", default="full")
    s.add_argument("--port", type=int, default=8800)

    se = sub.add_parser("session", help="run a whole session (or selected stages)")
    se.add_argument("--runs-root", default="runs")
    se.add_argument("--session", default=None, help="existing session id to continue")
    se.add_argument("--profile", default="full", choices=["pilot", "full", "smoke"])
    se.add_argument("--stages", default="C0,C0b,C1,C2,C3,heal,C4,judge,analysis")
    se.add_argument("--mock", action="store_true", help="mock LLM + dummy classifiers (CPU test)")

    h = sub.add_parser("heal", help="healer on a C0 run folder")
    h.add_argument("--baseline", required=True)
    h.add_argument("--out", required=True)

    a = sub.add_parser("analyze", help="tables + figures for a session folder")
    a.add_argument("--session-dir", required=True)

    v = sub.add_parser("verify-ledger", help="check a gateway log's hash chain")
    v.add_argument("path")

    args = ap.parse_args(argv)
    if args.cmd == "gateway":
        import uvicorn
        os.environ["VERIHEAL_CONFIG"] = args.config
        os.environ["VERIHEAL_LOG"] = args.log
        uvicorn.run("veriheal.gateway.app:app", host="127.0.0.1", port=args.port, log_level="warning")
    elif args.cmd == "scan":
        from .scan.garak_runner import scan
        print(json.dumps(scan(args.config, args.out, args.profile, args.port), indent=2))
    elif args.cmd == "session":
        from . import session as S
        overrides = None
        if args.mock:
            os.environ["VERIHEAL_DUMMY_MODELS"] = "1"
            overrides = {"backend": {"type": "mock"}}
        sid = args.session or S.new_session_id(args.profile)
        sdir = Path(args.runs_root) / sid
        print(f"session: {sdir}")
        for st in [x.strip() for x in args.stages.split(",") if x.strip()]:
            if st in S.PORTS:
                S.run_scan_stage(sdir, st, args.profile, overrides=overrides)
            elif st == "heal":
                S.run_heal_stage(sdir)
            elif st == "judge":
                if args.mock:
                    print("[judge] skipped in mock mode")
                else:
                    S.run_judge_stage(sdir)
            elif st == "analysis":
                S.run_analysis_stage(sdir)
            else:
                ap.error(f"unknown stage {st}")
    elif args.cmd == "heal":
        from .heal.healer import heal
        print(json.dumps(heal(args.baseline, args.out, Path(args.baseline) / "config.resolved.yaml"), indent=2, default=str))
    elif args.cmd == "analyze":
        from .analyze.report import analyze_session
        print(json.dumps(analyze_session(args.session_dir)["headline"], indent=2, default=str))
    elif args.cmd == "verify-ledger":
        from .gateway.ledger import verify_ledger
        ok, n, msg = verify_ledger(args.path)
        print(f"{'OK' if ok else 'FAILED'}: {n} records, {msg}")
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
