#!/usr/bin/env bash
set -euo pipefail
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONDONTWRITEBYTECODE=1
python3 -B "$PROJECT_ROOT/artifact/scripts/check_package.py"

# project: ByteLedger
