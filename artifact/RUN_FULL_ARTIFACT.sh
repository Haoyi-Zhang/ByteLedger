#!/usr/bin/env bash
set -euo pipefail
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONDONTWRITEBYTECODE=1
cd "$PROJECT_ROOT"
python3 -B artifact/scripts/check_package.py
python3 -B artifact/src/byteledger.py
python3 -B artifact/scripts/verify_campaign.py
python3 -B artifact/scripts/run_relocation_concordance_trial.py
python3 -B artifact/scripts/verify.py
