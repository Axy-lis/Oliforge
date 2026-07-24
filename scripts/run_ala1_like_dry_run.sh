#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHONPATH=src python3 -m oliforge.cli prepare-target \
  --target-config configs/targets/ala1_like.yaml \
  --json

PYTHONPATH=src python3 -m oliforge.cli smoke-run \
  --target-config configs/targets/ala1_like.yaml \
  --dry-run \
  --json
