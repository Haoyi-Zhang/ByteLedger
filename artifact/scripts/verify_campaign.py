#!/usr/bin/env python3
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGED_SUMMARY = ROOT / "artifact" / "evidence" / "evidence_summary.json"
PACKAGED_RESULTS = ROOT / "artifact" / "evidence" / "results.csv"
CAMPAIGN_DIR = ROOT / "artifact" / "experiments" / "campaign"
CAMPAIGN_SUMMARY = CAMPAIGN_DIR / "summary.json"
CAMPAIGN_RESULTS = CAMPAIGN_DIR / "results.csv"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def main() -> int:
    errors: list[str] = []
    if not CAMPAIGN_SUMMARY.exists():
        errors.append(f"missing regenerated campaign summary: {CAMPAIGN_SUMMARY.relative_to(ROOT)}")
    if not CAMPAIGN_RESULTS.exists():
        errors.append(f"missing regenerated campaign results: {CAMPAIGN_RESULTS.relative_to(ROOT)}")
    if errors:
        print(json.dumps({"project": "ByteLedger", "ok": False, "errors": errors}, indent=2))
        return 2

    packaged = read_json(PACKAGED_SUMMARY)["summary"]
    regenerated = read_json(CAMPAIGN_SUMMARY)
    keys = [
        "total_cases",
        "generated_objects",
        "installed_binaries",
        "agreements",
        "witnesses",
        "raw_text_diffs",
        "relocation_checked_cases",
        "interval_mismatches",
        "mnemonic_mismatches",
        "relocation_mismatches",
    ]
    for key in keys:
        if int(packaged.get(key, -1)) != int(regenerated.get(key, -2)):
            errors.append(f"campaign summary mismatch for {key}: packaged={packaged.get(key)} regenerated={regenerated.get(key)}")

    packaged_rows = read_csv(PACKAGED_RESULTS)
    regenerated_rows = read_csv(CAMPAIGN_RESULTS)
    if len(packaged_rows) != len(regenerated_rows):
        errors.append(f"campaign row-count mismatch: packaged={len(packaged_rows)} regenerated={len(regenerated_rows)}")
    else:
        for idx, (left, right) in enumerate(zip(packaged_rows, regenerated_rows)):
            for key in ["id", "family", "status", "raw_diff", "interval_agree", "mnemonic_agree", "reloc_agree", "ledger_fields"]:
                if str(left.get(key)) != str(right.get(key)):
                    errors.append(f"row {idx} mismatch for {key}: packaged={left.get(key)} regenerated={right.get(key)}")
                    break
            if errors and len(errors) >= 8:
                break

    out = {
        "project": "ByteLedger",
        "ok": not errors,
        "campaign_dir": str(CAMPAIGN_DIR.relative_to(ROOT)),
        "checked_cases": len(regenerated_rows),
        "summary": regenerated,
        "errors": errors,
    }
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0 if not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
