"""Complex prediction run package planning."""

from __future__ import annotations

import json
import shutil
import shlex
from pathlib import Path

from .config import TargetConfig


def _write_script(path: Path, command: list[str], blockers: list[str]) -> Path:
    lines = ["#!/usr/bin/env bash", "set -euo pipefail", ""]
    if blockers:
        lines.append("cat <<'EOF'")
        lines.append("Complex prediction cannot run yet:")
        lines.extend(f"- {blocker}" for blocker in blockers)
        lines.append("EOF")
        lines.append("exit 2")
    else:
        lines.append(" ".join(shlex.quote(part) for part in command))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.chmod(0o755)
    return path


def plan_complex_prediction(
    target: TargetConfig,
    output_dir: str | Path,
    *,
    proteinmpnn_sequence_dir: str | Path,
) -> dict[str, object]:
    destination = Path(output_dir).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    predictions_dir = destination / "predictions"
    complex_fastas_dir = destination / "complex_fastas"
    predictions_dir.mkdir(parents=True, exist_ok=True)
    complex_fastas_dir.mkdir(parents=True, exist_ok=True)

    colabfold_executable = shutil.which("colabfold_batch")
    blockers: list[str] = []
    if colabfold_executable is None:
        blockers.append("colabfold_batch is not available on PATH.")
    if not Path(proteinmpnn_sequence_dir).exists():
        blockers.append(f"ProteinMPNN sequence directory is missing: {Path(proteinmpnn_sequence_dir).resolve()}")
    blockers.append("Complex FASTA files require real ProteinMPNN binder sequences from completed RFdiffusion backbones.")

    command = [
        colabfold_executable or "colabfold_batch",
        str(complex_fastas_dir),
        str(predictions_dir),
    ]
    script_path = _write_script(destination / "run_colabfold_complexes.sh", command, blockers)

    plan = {
        "stage": "complex_prediction",
        "target_id": target.identifier,
        "dry_run": True,
        "ready_to_execute": not blockers,
        "blockers": blockers,
        "complex_fastas_dir": str(complex_fastas_dir.resolve()),
        "proteinmpnn_sequence_dir": str(Path(proteinmpnn_sequence_dir).resolve()),
        "expected_prediction_dir": str(predictions_dir.resolve()),
        "script_path": str(script_path),
        "command_preview": command,
    }
    with (destination / "complex_prediction_plan.json").open("w", encoding="utf-8") as handle:
        json.dump(plan, handle, indent=2)
    return plan
