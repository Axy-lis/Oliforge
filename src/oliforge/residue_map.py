"""Residue numbering preservation and target cropping helpers."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import csv
import json

from .exceptions import OliForgeError
from .structure import ResidueRef, extract_chain_residues


@dataclass(slots=True)
class ResidueMapEntry:
    chain_id: str
    original_residue_id: str
    original_sequence_number: int
    insertion_code: str
    residue_name: str
    prepared_index: int
    prepared_residue_id: str
    validation_status: str


def build_residue_map(
    structure_path: str | Path,
    *,
    chain_id: str,
    domain_start: int | None = None,
    domain_end: int | None = None,
) -> list[ResidueMapEntry]:
    residues = extract_chain_residues(structure_path, chain_id)
    kept = _filter_residues(residues, domain_start=domain_start, domain_end=domain_end)

    if not kept:
        raise OliForgeError("Residue crop removed every residue from the selected chain.")

    entries: list[ResidueMapEntry] = []
    for prepared_index, residue in enumerate(kept, start=1):
        prepared_residue_id = str(prepared_index)
        entries.append(
            ResidueMapEntry(
                chain_id=residue.chain_id,
                original_residue_id=residue.residue_id,
                original_sequence_number=residue.sequence_number,
                insertion_code=residue.insertion_code,
                residue_name=residue.residue_name,
                prepared_index=prepared_index,
                prepared_residue_id=prepared_residue_id,
                validation_status="kept",
            )
        )
    return entries


def _filter_residues(
    residues: list[ResidueRef],
    *,
    domain_start: int | None,
    domain_end: int | None,
) -> list[ResidueRef]:
    kept: list[ResidueRef] = []
    for residue in residues:
        if domain_start is not None and residue.sequence_number < domain_start:
            continue
        if domain_end is not None and residue.sequence_number > domain_end:
            continue
        kept.append(residue)
    return kept


def residue_map_as_dict(entries: list[ResidueMapEntry]) -> list[dict[str, object]]:
    return [asdict(entry) for entry in entries]


def write_residue_map(entries: list[ResidueMapEntry], output_path: str | Path) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() == ".csv":
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(asdict(entries[0]).keys()))
            writer.writeheader()
            for entry in entries:
                writer.writerow(asdict(entry))
    else:
        with path.open("w", encoding="utf-8") as handle:
            json.dump(residue_map_as_dict(entries), handle, indent=2)
    return path.resolve()


def mapped_residue_ids(entries: list[ResidueMapEntry]) -> set[str]:
    return {entry.original_residue_id for entry in entries}
