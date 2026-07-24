"""Import helpers for AlphaFold Server output bundles."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
import json
import shutil
from pathlib import Path
from typing import Any

import yaml

from .exceptions import OliForgeError


@dataclass(slots=True)
class AlphaFoldModelSummary:
    model_index: int
    model_path: Path
    summary_path: Path
    ranking_score: float
    ptm: float | None
    fraction_disordered: float | None
    has_clash: bool
    full_data_path: Path | None = None


def _load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def discover_alphafold_server_bundle(bundle_dir: str | Path) -> dict[str, Any]:
    root = Path(bundle_dir).resolve()
    if not root.exists():
        raise OliForgeError(f"AlphaFold bundle directory does not exist: {root}")

    job_request_candidates = sorted(root.glob("*_job_request.json"))
    if len(job_request_candidates) != 1:
        raise OliForgeError(f"Expected exactly one *_job_request.json in {root}.")
    job_request_path = job_request_candidates[0]
    job_request = _load_json(job_request_path)
    if not isinstance(job_request, list) or not job_request:
        raise OliForgeError(f"Unexpected AlphaFold job request format in {job_request_path}.")

    request = job_request[0]
    try:
        sequence = request["sequences"][0]["proteinChain"]["sequence"]
    except (KeyError, IndexError, TypeError) as exc:
        raise OliForgeError(f"Unable to extract protein sequence from {job_request_path}.") from exc

    sequence_text = str(sequence).strip().upper()
    if not sequence_text:
        raise OliForgeError(f"Extracted empty protein sequence from {job_request_path}.")

    summaries: list[AlphaFoldModelSummary] = []
    for summary_path in sorted(root.glob("*_summary_confidences_*.json")):
        suffix = summary_path.stem.rsplit("_", 1)[-1]
        if not suffix.isdigit():
            continue
        model_index = int(suffix)
        summary = _load_json(summary_path)
        model_path = root / f"{summary_path.stem.replace('_summary_confidences_', '_model_')}.cif"
        full_data_path = root / f"{summary_path.stem.replace('_summary_confidences_', '_full_data_')}.json"
        if not model_path.exists():
            raise OliForgeError(f"Missing model file for summary {summary_path}: {model_path}")
        summaries.append(
            AlphaFoldModelSummary(
                model_index=model_index,
                model_path=model_path,
                summary_path=summary_path,
                ranking_score=float(summary["ranking_score"]),
                ptm=float(summary["ptm"]) if summary.get("ptm") is not None else None,
                fraction_disordered=float(summary["fraction_disordered"])
                if summary.get("fraction_disordered") is not None
                else None,
                has_clash=bool(summary.get("has_clash", False)),
                full_data_path=full_data_path if full_data_path.exists() else None,
            )
        )

    if not summaries:
        raise OliForgeError(f"No AlphaFold summary_confidences JSON files found in {root}.")

    return {
        "bundle_dir": root,
        "job_request_path": job_request_path,
        "job_name": str(request.get("name", "")).strip(),
        "sequence": sequence_text,
        "request": request,
        "summaries": summaries,
    }


def select_alphafold_model(
    bundle: dict[str, Any],
    *,
    selected_model_index: int | None = None,
) -> tuple[AlphaFoldModelSummary, dict[str, Any]]:
    summaries: list[AlphaFoldModelSummary] = bundle["summaries"]
    by_index = {item.model_index: item for item in summaries}

    if selected_model_index is not None:
        if selected_model_index not in by_index:
            raise OliForgeError(
                f"Requested AlphaFold model index {selected_model_index} is not present in the bundle."
            )
        return by_index[selected_model_index], {
            "selection_mode": "explicit_model_index",
            "selected_model_index": selected_model_index,
        }

    highest = max(item.ranking_score for item in summaries)
    tied = sorted(
        (item for item in summaries if item.ranking_score == highest),
        key=lambda item: item.model_index,
    )
    selected = tied[0]
    return selected, {
        "selection_mode": "highest_ranking_score_then_lowest_index",
        "selected_model_index": selected.model_index,
        "selected_ranking_score": highest,
        "tied_model_indices": [item.model_index for item in tied],
    }


def _wrap_fasta(sequence: str, width: int = 60) -> str:
    return "\n".join(sequence[index : index + width] for index in range(0, len(sequence), width))


def import_alphafold_server_bundle(
    bundle_dir: str | Path,
    *,
    target_id: str,
    output_root: str | Path,
    config_path: str | Path,
    gene_id: str = "",
    protein_name: str = "",
    selected_model_index: int | None = None,
) -> dict[str, Any]:
    bundle = discover_alphafold_server_bundle(bundle_dir)
    selected, selection = select_alphafold_model(bundle, selected_model_index=selected_model_index)

    destination = Path(output_root).resolve()
    sequence_dir = destination / "sequences"
    structure_dir = destination / "structures" / target_id
    sequence_dir.mkdir(parents=True, exist_ok=True)
    structure_dir.mkdir(parents=True, exist_ok=True)

    fasta_path = sequence_dir / f"{target_id}.fasta"
    fasta_path.write_text(
        f">{target_id} source=alphafold_server length={len(bundle['sequence'])}\n"
        f"{_wrap_fasta(bundle['sequence'])}\n",
        encoding="utf-8",
    )

    model_copy_path = structure_dir / f"{target_id}_alphafold_model_{selected.model_index}.cif"
    shutil.copy2(selected.model_path, model_copy_path)

    job_request_copy_path = structure_dir / "alphafold_job_request.json"
    shutil.copy2(bundle["job_request_path"], job_request_copy_path)
    summary_copy_path = structure_dir / f"alphafold_summary_confidences_{selected.model_index}.json"
    shutil.copy2(selected.summary_path, summary_copy_path)
    full_data_copy_path = None
    if selected.full_data_path is not None:
        full_data_copy_path = structure_dir / f"alphafold_full_data_{selected.model_index}.json"
        shutil.copy2(selected.full_data_path, full_data_copy_path)

    metadata_path = structure_dir / "alphafold_bundle_metadata.json"
    metadata = {
        "job_name": bundle["job_name"],
        "sequence_length": len(bundle["sequence"]),
        "selection": selection,
        "available_models": [asdict(summary) for summary in bundle["summaries"]],
        "source_bundle_dir": str(bundle["bundle_dir"]),
        "source_job_request_path": str(bundle["job_request_path"]),
    }
    with metadata_path.open("w", encoding="utf-8") as handle:
        json.dump(metadata, handle, indent=2, default=str)

    target_config_path = Path(config_path).resolve()
    target_config_path.parent.mkdir(parents=True, exist_ok=True)
    target_config = {
        "identifier": target_id,
        "gene_id": gene_id,
        "protein_name": protein_name or bundle["job_name"] or target_id,
        "sequence_path": str(fasta_path),
        "structure": {
            "path": str(model_copy_path),
            "chain_id": "A",
            "confidence_note": "Full-length AlphaFold Server model imported without automatic cropping.",
            "metadata": {
                "source": "alphafold_server",
                "selected_model_index": selected.model_index,
                "selection_mode": selection["selection_mode"],
                "summary_confidence_path": str(summary_copy_path),
                "full_data_path": str(full_data_copy_path) if full_data_copy_path else None,
                "bundle_metadata_path": str(metadata_path),
            },
        },
        "hotspots": [],
        "notes": [
            "No hotspots are defined yet. Binder generation must remain blocked until explicit residues are supplied.",
            f"No automatic domain crop was applied. Full-length {target_id} is preserved until an explicit crop is chosen.",
        ],
        "excluded_residues": [],
        "example_only": False,
        "metadata": {
            "source_bundle_dir": str(bundle["bundle_dir"]),
            "imported_on": date.today().isoformat(),
            "source_job_name": bundle["job_name"],
            "selected_model_index": selected.model_index,
            "selection_details": selection,
        },
    }
    with target_config_path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(target_config, handle, sort_keys=False)

    return {
        "target_id": target_id,
        "sequence_path": str(fasta_path.resolve()),
        "structure_path": str(model_copy_path.resolve()),
        "config_path": str(target_config_path),
        "selected_model_index": selected.model_index,
        "selection_details": selection,
        "metadata_path": str(metadata_path.resolve()),
    }
