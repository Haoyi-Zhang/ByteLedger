#!/usr/bin/env python3
from __future__ import annotations
import csv, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
reports = sorted((ROOT / 'experiments').glob('*/*_report.json'))
errors = []
def expect(cond, msg):
    if not cond:
        errors.append(msg)
expect(bool(reports), 'no experiment report found; run artifact/scripts/run_relocation_concordance_trial.py first')
checked = []
for report_path in reports:
    report = json.loads(report_path.read_text(encoding='utf-8', errors='ignore'))
    checked.append(str(report_path.relative_to(ROOT)))
    expect(report.get('ok') is True, f'report not ok: {report_path}')
    quality = report.get('quality', {})
    decisions = quality.get('total_decisions') or report.get('decisions') or quality.get('decisions')
    if decisions is not None:
        expect(int(decisions) >= 1000, f'too few decisions in {report_path}')
    paths = report.get('paths', {})
    csv_rel = paths.get('decisions_csv')
    if csv_rel:
        csv_path = ROOT.parent / csv_rel if csv_rel.startswith('artifact/') else ROOT / csv_rel
        expect(csv_path.exists(), f'missing decisions csv {csv_rel}')
        if csv_path.exists():
            with csv_path.open(newline='', encoding='utf-8', errors='ignore') as fh:
                rows = list(csv.DictReader(fh))
            expect(len(rows) >= 1000, f'too few decision rows in {csv_rel}')
    holdout = paths.get('holdout_pack')
    if holdout:
        holdout_path = ROOT.parent / holdout if holdout.startswith('artifact/') else ROOT / holdout
        expect(holdout_path.exists(), f'missing holdout pack {holdout}')
if errors:
    print(json.dumps({'project':'ByteLedger','ok':False,'errors':errors,'checked':checked}, indent=2))
    sys.exit(1)
print(json.dumps({'project':'ByteLedger','ok':True,'checked':checked}, indent=2))
