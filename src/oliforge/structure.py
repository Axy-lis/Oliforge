"""Structure loading and validation utilities."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from Bio.Data.PDBData import protein_letters_3to1
from Bio.PDB import MMCIFParser, PDBIO, PDBParser, Select
from Bio.PDB.Polypeptide import is_aa

from .exceptions import OliForgeError


@dataclass(slots=True)
class ResidueRef:
    chain_id: str
    sequence_number: int
    insertion_code: str
    residue_name: str

    @property
    def residue_id(self) -> str:
        return f"{self.sequence_number}{self.insertion_code}".strip()


def detect_structure_format(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdb":
        return "pdb"
    if suffix in {".cif", ".mmcif"}:
        return "mmcif"
    raise OliForgeError(f"Unsupported structure format for {path}. Expected .pdb, .cif, or .mmcif.")


def load_structure(path: str | Path):
    structure_path = Path(path)
    if not structure_path.exists():
        raise OliForgeError(f"Structure file does not exist: {structure_path}")

    fmt = detect_structure_format(structure_path)
    try:
        if fmt == "pdb":
            parser = PDBParser(QUIET=True)
        else:
            parser = MMCIFParser(QUIET=True)
        return parser.get_structure(structure_path.stem, structure_path)
    except Exception as exc:  # pragma: no cover - BioPython raises varied parser errors
        raise OliForgeError(f"Failed to parse structure file {structure_path}: {exc}") from exc


def extract_chain_residues(path: str | Path, chain_id: str) -> list[ResidueRef]:
    structure = load_structure(path)
    residues: list[ResidueRef] = []

    for model in structure:
        if chain_id not in model:
            continue
        chain = model[chain_id]
        for residue in chain:
            hetfield, sequence_number, insertion_code = residue.id
            if hetfield.strip():
                continue
            if not is_aa(residue, standard=True):
                continue
            residues.append(
                ResidueRef(
                    chain_id=chain_id,
                    sequence_number=int(sequence_number),
                    insertion_code=insertion_code.strip(),
                    residue_name=residue.resname,
                )
            )
        break

    if not residues:
        raise OliForgeError(
            f"No standard amino-acid residues found for chain {chain_id} in {Path(path).resolve()}."
        )
    return residues


def validate_structure(path: str | Path, *, chain_id: str | None = None) -> dict[str, object]:
    structure = load_structure(path)
    models = list(structure)
    chains = sorted({chain.id for model in models for chain in model})

    if not chains:
        raise OliForgeError(
            f"No standard amino-acid residues or chains were detected in structure {Path(path).resolve()}."
        )

    if chain_id is not None and chain_id not in chains:
        raise OliForgeError(f"Chain {chain_id} was not found in structure {Path(path).resolve()}.")

    residues_by_chain: dict[str, int] = {}
    for chain_name in chains:
        residues_by_chain[chain_name] = len(extract_chain_residues(path, chain_name))

    return {
        "path": str(Path(path).resolve()),
        "model_count": len(models),
        "chains": chains,
        "residue_counts": residues_by_chain,
        "selected_chain": chain_id,
    }


def residue_sequence(path: str | Path, chain_id: str) -> str:
    residues = extract_chain_residues(path, chain_id)
    letters: list[str] = []
    for residue in residues:
        residue_name = residue.residue_name.upper()
        if residue_name not in protein_letters_3to1:
            raise OliForgeError(
                f"Unsupported residue name {residue.residue_name} in chain {chain_id} of {Path(path).resolve()}."
            )
        letters.append(protein_letters_3to1[residue_name].upper())
    return "".join(letters)


class _PreparedChainSelect(Select):
    def __init__(self, chain_id: str, domain_start: int | None, domain_end: int | None) -> None:
        self.chain_id = chain_id
        self.domain_start = domain_start
        self.domain_end = domain_end

    def accept_chain(self, chain) -> bool:
        return chain.id == self.chain_id

    def accept_residue(self, residue) -> bool:
        hetfield, sequence_number, _ = residue.id
        if hetfield.strip():
            return False
        if not is_aa(residue, standard=True):
            return False
        if self.domain_start is not None and sequence_number < self.domain_start:
            return False
        if self.domain_end is not None and sequence_number > self.domain_end:
            return False
        return True


def write_prepared_pdb(
    input_path: str | Path,
    *,
    chain_id: str,
    output_path: str | Path,
    domain_start: int | None = None,
    domain_end: int | None = None,
) -> Path:
    structure = load_structure(input_path)
    output = Path(output_path).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    io = PDBIO()
    io.set_structure(structure)
    io.save(str(output), _PreparedChainSelect(chain_id, domain_start, domain_end))
    if not output.exists() or output.stat().st_size == 0:
        raise OliForgeError(f"Failed to write prepared PDB: {output}")
    return output
