#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "artifact" / "src"))
from relocation_concordance_trial import run_relocation_concordance_trial

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the RelocationConcordance suite for ByteLedger")
    parser.add_argument("--mode", choices=["quick", "full"], default="full")
    args = parser.parse_args()
    result = run_relocation_concordance_trial(ROOT, args.mode)
    print(json.dumps({"project": result["project"], "method": result["method"], "trial": result["trial"], "ok": result["ok"], "decisions": result["quality"]["total_decisions"]}, sort_keys=True))
    raise SystemExit(0 if result["ok"] else 2)
