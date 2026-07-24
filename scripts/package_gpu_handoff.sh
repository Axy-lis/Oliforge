#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

mkdir -p handoff

PACKAGE="handoff/oliforge_ala1_like_gpu_handoff.tar.gz"

tar -czf "$PACKAGE" \
  README.md \
  pyproject.toml \
  configs/targets/ala1_like.yaml \
  data/raw/sequences/ala1_like.fasta \
  data/raw/structures/ala1_like/ala1_like_alphafold_model_0.cif \
  data/raw/structures/ala1_like/alphafold_summary_confidences_0.json \
  data/prepared/ala1_like/prepared_target.pdb \
  data/prepared/ala1_like/residue_map.json \
  data/prepared/ala1_like/prepared_target.json \
  docs/ala1_like_pipeline_steps.md \
  docs/friend_gpu_handoff.md \
  scripts/run_ala1_like_dry_run.sh \
  src \
  tests

echo "$PACKAGE"
