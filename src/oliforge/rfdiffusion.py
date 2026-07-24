"""RFdiffusion run package planning."""

from __future__ import annotations

import json
import shlex
from pathlib import Path

from .config import TargetConfig
from .residue_map import ResidueMapEntry


def _write_script(path: Path, command: list[str], blockers: list[str]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["#!/usr/bin/env bash", "set -euo pipefail", ""]
    if blockers:
        lines.append("cat <<'EOF'")
        lines.append("RFdiffusion cannot run yet:")
        lines.extend(f"- {blocker}" for blocker in blockers)
        lines.append("EOF")
        lines.append("exit 2")
    else:
        lines.append(" ".join(shlex.quote(part) for part in command))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.chmod(0o755)
    return path


def _target_contig(target: TargetConfig, residue_map: list[ResidueMapEntry]) -> str:
    configured = target.design.get("rfdiffusion", {}).get("target_contig")
    if configured:
        return str(configured)
    first = residue_map[0].original_residue_id
    last = residue_map[-1].original_residue_id
    return f"{target.structure.chain_id}{first}-{last}"


def _hotspot_tokens(target: TargetConfig) -> list[str]:
    return [f"{target.structure.chain_id}{hotspot.residue_id}" for hotspot in target.hotspots]


def plan_rfdiffusion_run(
    target: TargetConfig,
    output_dir: str | Path,
    *,
    prepared_pdb: str | Path,
    residue_map: list[ResidueMapEntry],
    repo_root: str | Path,
) -> dict[str, object]:
    destination = Path(output_dir).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    backbones_dir = destination / "backbones"
    backbones_dir.mkdir(parents=True, exist_ok=True)

    root = Path(repo_root).resolve()
    rfdiffusion_script = root / "external" / "RFdiffusion" / "scripts" / "run_inference.py"
    rfdiffusion_config = target.design.get("rfdiffusion", {})
    target_contig = _target_contig(target, residue_map)
    binder_contig = rfdiffusion_config.get("binder_contig")
    num_designs = rfdiffusion_config.get("num_designs")
    hotspot_tokens = _hotspot_tokens(target)

    blockers: list[str] = []
    if not rfdiffusion_script.exists():
        blockers.append(f"RFdiffusion script is missing: {rfdiffusion_script}")
    if not binder_contig:
        blockers.append("design.rfdiffusion.binder_contig must be set explicitly, for example '60-80'.")
    if num_designs is None:
        blockers.append("design.rfdiffusion.num_designs must be set explicitly.")
    if not hotspot_tokens:
        blockers.append("At least one hotspot residue must be configured before RFdiffusion.")

    contig = f"{target_contig}/0 {binder_contig or '<binder_contig>'}"
    hotspot_arg = "[" + ",".join(f"'{token}'" for token in hotspot_tokens) + "]"
    command = [
        str(rfdiffusion_script),
        "--config-name",
        "base",
        f"inference.input_pdb={Path(prepared_pdb).resolve()}",
        f"inference.output_prefix={backbones_dir / 'design'}",
        f"inference.num_designs={num_designs if num_designs is not None else '<num_designs>'}",
        f"contigmap.contigs=[{contig}]",
        f"ppi.hotspot_res={hotspot_arg}",
    ]
    script_path = _write_script(destination / "run_rfdiffusion.sh", command, blockers)

    plan = {
        "stage": "rfdiffusion",
        "target_id": target.identifier,
        "dry_run": True,
        "ready_to_execute": not blockers,
        "blockers": blockers,
        "prepared_pdb": str(Path(prepared_pdb).resolve()),
        "target_contig": target_contig,
        "binder_contig": binder_contig,
        "hotspot_res": hotspot_tokens,
        "expected_backbone_dir": str(backbones_dir.resolve()),
        "script_path": str(script_path),
        "command_preview": command,
    }
    with (destination / "rfdiffusion_plan.json").open("w", encoding="utf-8") as handle:
        json.dump(plan, handle, indent=2)
    return plan
