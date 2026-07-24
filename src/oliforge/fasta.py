"""FASTA parsing and validation helpers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .exceptions import OliForgeError

VALID_AA = set("ACDEFGHIKLMNPQRSTVWYBXZJUO*-")


@dataclass(slots=True)
class FastaRecord:
    identifier: str
    description: str
    sequence: str


def parse_fasta(path: str | Path) -> list[FastaRecord]:
    fasta_path = Path(path)
    if not fasta_path.exists():
        raise OliForgeError(f"FASTA file does not exist: {fasta_path}")

    records: list[FastaRecord] = []
    header: str | None = None
    sequence_chunks: list[str] = []

    with fasta_path.open("r", encoding="utf-8") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith(">"):
                if header is not None:
                    records.append(_build_record(header, sequence_chunks))
                header = line[1:].strip()
                sequence_chunks = []
                continue
            if header is None:
                raise OliForgeError("FASTA content is malformed: sequence line encountered before header.")
            sequence_chunks.append(line)

    if header is None:
        raise OliForgeError("FASTA file contains no records.")

    records.append(_build_record(header, sequence_chunks))
    return records


def _build_record(header: str, sequence_chunks: list[str]) -> FastaRecord:
    identifier, _, description = header.partition(" ")
    sequence = "".join(sequence_chunks).upper()
    if not identifier:
        raise OliForgeError("FASTA record is missing an identifier.")
    if not sequence:
        raise OliForgeError(f"FASTA record {identifier} has an empty sequence.")
    invalid = sorted(set(sequence) - VALID_AA)
    if invalid:
        raise OliForgeError(
            f"FASTA record {identifier} contains invalid characters: {', '.join(invalid)}"
        )
    return FastaRecord(identifier=identifier, description=description.strip(), sequence=sequence)


def validate_fasta(path: str | Path) -> dict[str, object]:
    records = parse_fasta(path)
    seen: set[str] = set()
    duplicates: list[str] = []
    lengths: dict[str, int] = {}
    for record in records:
        if record.identifier in seen:
            duplicates.append(record.identifier)
        seen.add(record.identifier)
        lengths[record.identifier] = len(record.sequence)

    if duplicates:
        duplicates_text = ", ".join(sorted(set(duplicates)))
        raise OliForgeError(f"FASTA contains duplicate identifiers: {duplicates_text}")

    return {
        "path": str(Path(path).resolve()),
        "record_count": len(records),
        "identifiers": [record.identifier for record in records],
        "lengths": lengths,
    }
