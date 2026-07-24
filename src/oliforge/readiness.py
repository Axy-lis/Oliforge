"""Readiness and blocker reporting for target design stages."""

from __future__ import annotations

from .config import TargetConfig


def compute_design_readiness(
    target: TargetConfig,
    *,
    sequence_structure_exact_match: bool,
    validated_hotspot_count: int,
) -> dict[str, object]:
    blockers: list[str] = []
    if not sequence_structure_exact_match:
        blockers.append("FASTA sequence does not exactly match the selected structure chain.")
    if validated_hotspot_count == 0:
        blockers.append("No explicit hotspot residues are defined for binder generation.")

    return {
        "design_ready": not blockers,
        "blockers": blockers,
        "hotspot_count": validated_hotspot_count,
        "has_domain_crop": target.structure.domain_start is not None or target.structure.domain_end is not None,
    }
