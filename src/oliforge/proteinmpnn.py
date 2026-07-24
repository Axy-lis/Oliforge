"""ProteinMPNN run package planning."""

from __future__ import annotations

import json
import shlex
from pathlib import Path

from .config import TargetConfig


def _write_script(path: Path, command: list[str], blockers: list[str]) -> Path:
    lines = ["#!/usr/bin/env bash", "set -euo pipefail", ""]
    if blockers:
        lines.append("cat <<'EOF'")
        lines.append("ProteinMPNN cannot run yet:")
        lines.extend(f"- {blocker}" for blocker in blockers)
        lines.append("EOF")
        lines.append("exit 2")
    else:
        lines.append(" ".join(shlex.quote(part) for part in command))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.chmod(0o755)
    return path


def plan_proteinmpnn_run(
    target: TargetConfig,
    output_dir: str | Path,
    *,
    rfdiffusion_backbone_dir: str | Path,
    repo_root: str | Path,
) -> dict[str, object]:
    destination = Path(output_dir).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    sequences_dir = destination / "sequences"
    sequences_dir.mkdir(parents=True, exist_ok=True)

    root = Path(repo_root).resolve()
    proteinmpnn_script = root / "external" / "ProteinMPNN" / "protein_mpnn_run.py"
    proteinmpnn_config = target.design.get("proteinmpnn", {})
    binder_chain_id = proteinmpnn_config.get("binder_chain_id")
    sequences_per_backbone = proteinmpnn_config.get("sequences_per_backbone")
    sampling_temp = proteinmpnn_config.get("sampling_temp")

    blockers: list[str] = []
    if not proteinmpnn_script.exists():
        blockers.append(f"ProteinMPNN script is missing: {proteinmpnn_script}")
    if not Path(rfdiffusion_backbone_dir).exists():
        blockers.append(f"RFdiffusion backbone directory is missing: {Path(rfdiffusion_backbone_dir).resolve()}")
    if not binder_chain_id:
        blockers.append("design.proteinmpnn.binder_chain_id must be set after confirming RFdiffusion output chain IDs.")
    if sequences_per_backbone is None:
        blockers.append("design.proteinmpnn.sequences_per_backbone must be set explicitly.")
    if not sampling_temp:
        blockers.append("design.proteinmpnn.sampling_temp must be set explicitly.")

    command = [
        "python",
        str(proteinmpnn_script),
        "--pdb_path",
        "<one_RFdiffusion_backbone.pdb>",
        "--pdb_path_chains",
        str(binder_chain_id or "<binder_chain_id>"),
        "--out_folder",
        str(sequences_dir),
        "--num_seq_per_target",
        str(sequences_per_backbone if sequences_per_backbone is not None else "<sequences_per_backbone>"),
        "--sampling_temp",
        str(sampling_temp or "<sampling_temp>"),
    ]
    script_path = _write_script(destination / "run_proteinmpnn.sh", command, blockers)

    plan = {
        "stage": "proteinmpnn",
        "target_id": target.identifier,
        "dry_run": True,
        "ready_to_execute": not blockers,
        "blockers": blockers,
        "rfdiffusion_backbone_dir": str(Path(rfdiffusion_backbone_dir).resolve()),
        "expected_sequence_dir": str(sequences_dir.resolve()),
        "script_path": str(script_path),
        "command_preview": command,
    }
    with (destination / "proteinmpnn_plan.json").open("w", encoding="utf-8") as handle:
        json.dump(plan, handle, indent=2)
    return plan
