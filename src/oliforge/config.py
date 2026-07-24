"""Configuration models and YAML loaders."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .exceptions import OliForgeError


def _ensure_mapping(data: Any, context: str) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise OliForgeError(f"{context} must be a YAML mapping.")
    return data


def _ensure_list(data: Any, context: str) -> list[Any]:
    if data is None:
        return []
    if not isinstance(data, list):
        raise OliForgeError(f"{context} must be a list.")
    return data


def _resolve_path(value: str | Path, base_dir: Path) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = (base_dir / path).resolve()
    return path


def _validate_existing_path(path: Path, field_name: str) -> None:
    if not path.exists():
        raise OliForgeError(f"{field_name} does not exist: {path}")


@dataclass(slots=True)
class HotspotConfig:
    residue_id: str
    rationale: str = ""

    @classmethod
    def from_data(cls, data: Any) -> "HotspotConfig":
        if isinstance(data, str):
            residue_id = data.strip()
            rationale = ""
        else:
            mapping = _ensure_mapping(data, "hotspot entry")
            residue_id = str(mapping.get("residue_id", "")).strip()
            rationale = str(mapping.get("rationale", "")).strip()

        if not residue_id:
            raise OliForgeError("hotspot residue_id is required.")

        return cls(residue_id=residue_id, rationale=rationale)


@dataclass(slots=True)
class StructureConfig:
    path: Path
    chain_id: str
    format: str | None = None
    domain_start: int | None = None
    domain_end: int | None = None
    confidence_note: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_data(
        cls,
        data: Any,
        *,
        base_dir: Path,
        strict_paths: bool,
    ) -> "StructureConfig":
        mapping = _ensure_mapping(data, "structure")
        chain_id = str(mapping.get("chain_id", "")).strip()
        if not chain_id:
            raise OliForgeError("structure.chain_id is required.")

        raw_path = mapping.get("path")
        if not raw_path:
            raise OliForgeError("structure.path is required.")

        path = _resolve_path(raw_path, base_dir)
        if strict_paths:
            _validate_existing_path(path, "structure.path")

        format_hint = mapping.get("format")
        format_value = str(format_hint).strip().lower() if format_hint else None
        domain_start = mapping.get("domain_start")
        domain_end = mapping.get("domain_end")
        if domain_start is not None and not isinstance(domain_start, int):
            raise OliForgeError("structure.domain_start must be an integer.")
        if domain_end is not None and not isinstance(domain_end, int):
            raise OliForgeError("structure.domain_end must be an integer.")
        if domain_start is not None and domain_end is not None and domain_start > domain_end:
            raise OliForgeError("structure.domain_start cannot be greater than domain_end.")

        return cls(
            path=path,
            chain_id=chain_id,
            format=format_value,
            domain_start=domain_start,
            domain_end=domain_end,
            confidence_note=str(mapping.get("confidence_note", "")).strip(),
            metadata=_ensure_mapping(mapping.get("metadata") or {}, "structure.metadata"),
        )


@dataclass(slots=True)
class TargetConfig:
    identifier: str
    gene_id: str = ""
    protein_name: str = ""
    sequence_path: Path | None = None
    structure: StructureConfig | None = None
    hotspots: list[HotspotConfig] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    excluded_residues: list[str] = field(default_factory=list)
    example_only: bool = False
    design: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_data(
        cls,
        data: Any,
        *,
        base_dir: Path,
        strict_paths: bool,
    ) -> "TargetConfig":
        mapping = _ensure_mapping(data, "target config")
        identifier = str(mapping.get("identifier", "")).strip()
        if not identifier:
            raise OliForgeError("identifier is required.")

        sequence_path = None
        raw_sequence_path = mapping.get("sequence_path")
        if raw_sequence_path:
            sequence_path = _resolve_path(raw_sequence_path, base_dir)
            if strict_paths:
                _validate_existing_path(sequence_path, "sequence_path")

        structure_data = mapping.get("structure")
        structure = None
        if structure_data is not None:
            structure = StructureConfig.from_data(
                structure_data,
                base_dir=base_dir,
                strict_paths=strict_paths,
            )

        hotspots = [HotspotConfig.from_data(item) for item in _ensure_list(mapping.get("hotspots"), "hotspots")]
        notes = [str(note).strip() for note in _ensure_list(mapping.get("notes"), "notes")]
        excluded_residues = [str(residue).strip() for residue in _ensure_list(mapping.get("excluded_residues"), "excluded_residues")]

        if not structure:
            raise OliForgeError("structure is required.")
        if sequence_path is None:
            raise OliForgeError("sequence_path is required.")

        return cls(
            identifier=identifier,
            gene_id=str(mapping.get("gene_id", "")).strip(),
            protein_name=str(mapping.get("protein_name", "")).strip(),
            sequence_path=sequence_path,
            structure=structure,
            hotspots=hotspots,
            notes=notes,
            excluded_residues=excluded_residues,
            example_only=bool(mapping.get("example_only", False)),
            design=_ensure_mapping(mapping.get("design") or {}, "design"),
            metadata=_ensure_mapping(mapping.get("metadata") or {}, "metadata"),
        )


@dataclass(slots=True)
class BackendConfig:
    rfdiffusion_repo: Path | None = None
    proteinmpnn_repo: Path | None = None
    colabfold_executable: str = "colabfold_batch"
    require_gpu: bool = False

    @classmethod
    def from_data(cls, data: Any, *, base_dir: Path) -> "BackendConfig":
        mapping = _ensure_mapping(data or {}, "backend")
        rfdiffusion_repo = mapping.get("rfdiffusion_repo")
        proteinmpnn_repo = mapping.get("proteinmpnn_repo")
        return cls(
            rfdiffusion_repo=_resolve_path(rfdiffusion_repo, base_dir) if rfdiffusion_repo else None,
            proteinmpnn_repo=_resolve_path(proteinmpnn_repo, base_dir) if proteinmpnn_repo else None,
            colabfold_executable=str(mapping.get("colabfold_executable", "colabfold_batch")).strip(),
            require_gpu=bool(mapping.get("require_gpu", False)),
        )


@dataclass(slots=True)
class RunConfig:
    run_root: Path
    prepared_root: Path
    dry_run: bool = True
    mock_mode: bool = True

    @classmethod
    def from_data(cls, data: Any, *, base_dir: Path) -> "RunConfig":
        mapping = _ensure_mapping(data or {}, "run")
        run_root = _resolve_path(mapping.get("run_root", "runs"), base_dir)
        prepared_root = _resolve_path(mapping.get("prepared_root", "data/prepared"), base_dir)
        return cls(
            run_root=run_root,
            prepared_root=prepared_root,
            dry_run=bool(mapping.get("dry_run", True)),
            mock_mode=bool(mapping.get("mock_mode", True)),
        )


@dataclass(slots=True)
class ProjectConfig:
    project_name: str
    description: str = ""
    target_configs: list[Path] = field(default_factory=list)
    backend: BackendConfig = field(default_factory=BackendConfig)
    run: RunConfig = field(default_factory=lambda: RunConfig(Path("runs"), Path("data/prepared")))

    @classmethod
    def from_data(
        cls,
        data: Any,
        *,
        base_dir: Path,
        strict_paths: bool,
    ) -> "ProjectConfig":
        mapping = _ensure_mapping(data, "project config")
        project_name = str(mapping.get("project_name", "")).strip()
        if not project_name:
            raise OliForgeError("project_name is required.")

        raw_target_configs = _ensure_list(mapping.get("target_configs"), "target_configs")
        target_configs = [_resolve_path(item, base_dir) for item in raw_target_configs]
        if strict_paths:
            for path in target_configs:
                _validate_existing_path(path, "target_configs entry")

        backend = BackendConfig.from_data(mapping.get("backend"), base_dir=base_dir)
        run = RunConfig.from_data(mapping.get("run"), base_dir=base_dir)
        return cls(
            project_name=project_name,
            description=str(mapping.get("description", "")).strip(),
            target_configs=target_configs,
            backend=backend,
            run=run,
        )


def _load_yaml(path: Path) -> Any:
    try:
        with path.open("r", encoding="utf-8") as handle:
            return yaml.safe_load(handle)
    except yaml.YAMLError as exc:
        raise OliForgeError(f"Failed to parse YAML config {path}: {exc}") from exc


def load_target_config(path: str | Path, *, strict_paths: bool = True) -> TargetConfig:
    config_path = Path(path).resolve()
    data = _load_yaml(config_path)
    return TargetConfig.from_data(data, base_dir=config_path.parent, strict_paths=strict_paths)


def load_project_config(path: str | Path, *, strict_paths: bool = True) -> ProjectConfig:
    config_path = Path(path).resolve()
    data = _load_yaml(config_path)
    return ProjectConfig.from_data(data, base_dir=config_path.parent, strict_paths=strict_paths)
