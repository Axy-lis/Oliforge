"""Hotspot validation against target residue mappings."""

from __future__ import annotations

from .config import HotspotConfig
from .exceptions import OliForgeError
from .residue_map import ResidueMapEntry, mapped_residue_ids


def validate_hotspots(
    hotspots: list[HotspotConfig],
    residue_map: list[ResidueMapEntry],
    *,
    excluded_residues: list[str] | None = None,
) -> dict[str, object]:
    excluded = set(excluded_residues or [])
    mapped = mapped_residue_ids(residue_map)
    validated: list[dict[str, str]] = []

    for hotspot in hotspots:
        residue_id = hotspot.residue_id.strip()
        if residue_id in excluded:
            raise OliForgeError(f"Hotspot {residue_id} is excluded from targeting.")
        if residue_id not in mapped:
            raise OliForgeError(f"Hotspot {residue_id} is not present in the prepared residue map.")
        validated.append({"residue_id": residue_id, "rationale": hotspot.rationale})

    return {
        "count": len(validated),
        "hotspots": validated,
        "excluded_residues": sorted(excluded),
    }
