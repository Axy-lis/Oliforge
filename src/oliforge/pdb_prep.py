"""Target preparation workflow."""

from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path

from .config import TargetConfig
from .fasta import parse_fasta, validate_fasta
from .hotspots import validate_hotspots
from .readiness import compute_design_readiness
from .residue_map import build_residue_map, residue_map_as_dict, write_residue_map
from .structure import residue_sequence, validate_structure, write_prepared_pdb


def validate_sequence_structure_match(target: TargetConfig) -> dict[str, object]:
    records = parse_fasta(target.sequence_path)
    if len(records) != 1:
        return {
            "status": "skipped",
            "reason": "Exact sequence-to-structure comparison currently expects a single FASTA record.",
        }
    if target.structure.domain_start is not None or target.structure.domain_end is not None:
        return {
            "status": "skipped",
            "reason": "Exact sequence-to-structure comparison was skipped because an explicit domain crop is configured.",
        }

    fasta_sequence = records[0].sequence
    structure_sequence = residue_sequence(target.structure.path, target.structure.chain_id)
    exact_match = fasta_sequence == structure_sequence
    return {
        "status": "ok" if exact_match else "mismatch",
        "fasta_length": len(fasta_sequence),
        "structure_length": len(structure_sequence),
        "exact_match": exact_match,
        "fasta_identifier": records[0].identifier,
    }


def prepare_target(target: TargetConfig, output_dir: str | Path) -> dict[str, object]:
    destination = Path(output_dir).resolve()
    destination.mkdir(parents=True, exist_ok=True)

    fasta_report = validate_fasta(target.sequence_path)
    structure_report = validate_structure(target.structure.path, chain_id=target.structure.chain_id)
    residue_map = build_residue_map(
        target.structure.path,
        chain_id=target.structure.chain_id,
        domain_start=target.structure.domain_start,
        domain_end=target.structure.domain_end,
    )
    sequence_match_report = validate_sequence_structure_match(target)
    hotspot_report = validate_hotspots(
        target.hotspots,
        residue_map,
        excluded_residues=target.excluded_residues,
    )
    readiness_report = compute_design_readiness(
        target,
        sequence_structure_exact_match=bool(sequence_match_report.get("exact_match", False))
        if sequence_match_report.get("status") != "skipped"
        else True,
        validated_hotspot_count=int(hotspot_report["count"]),
    )

    residue_map_path = write_residue_map(residue_map, destination / "residue_map.json")
    prepared_pdb_path = write_prepared_pdb(
        target.structure.path,
        chain_id=target.structure.chain_id,
        output_path=destination / "prepared_target.pdb",
        domain_start=target.structure.domain_start,
        domain_end=target.structure.domain_end,
    )
    summary_path = destination / "prepared_target.json"
    summary = {
        "target": asdict(target),
        "fasta_report": fasta_report,
        "structure_report": structure_report,
        "sequence_structure_match": sequence_match_report,
        "hotspot_report": hotspot_report,
        "readiness_report": readiness_report,
        "residue_map_path": str(residue_map_path),
        "prepared_pdb_path": str(prepared_pdb_path),
    }
    with summary_path.open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2, default=str)

    return {
        "output_dir": str(destination),
        "prepared_summary": str(summary_path.resolve()),
        "prepared_pdb": str(prepared_pdb_path),
        "residue_map_entries": len(residue_map),
        "validated_hotspots": hotspot_report["count"],
        "sequence_structure_match": sequence_match_report,
        "readiness_report": readiness_report,
    }
