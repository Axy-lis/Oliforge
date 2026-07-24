"""Local environment audit helpers."""

from __future__ import annotations

from pathlib import Path
import platform
import shutil
import subprocess
import sys


def run_probe(command: list[str]) -> str | None:
    try:
        result = subprocess.run(command, check=False, capture_output=True, text=True, timeout=5)
    except (FileNotFoundError, subprocess.SubprocessError):
        return None

    output = (result.stdout or result.stderr).strip()
    return output or None


def audit_environment(repo_root: str | Path) -> dict[str, object]:
    root = Path(repo_root).resolve()
    executables = [
        "python3",
        "git",
        "docker",
        "apptainer",
        "nvidia-smi",
        "colabfold_batch",
    ]
    executable_paths = {name: shutil.which(name) for name in executables}

    external_paths = {
        "rfdiffusion_repo": str((root / "external" / "RFdiffusion").resolve()),
        "proteinmpnn_repo": str((root / "external" / "ProteinMPNN").resolve()),
    }
    external_presence = {name: Path(path).exists() for name, path in external_paths.items()}

    return {
        "repo_root": str(root),
        "platform": platform.platform(),
        "python_version": sys.version,
        "python_executable": sys.executable,
        "cuda_probe": run_probe(["nvidia-smi"]),
        "git_head": run_probe(["git", "rev-parse", "--short", "HEAD"]),
        "executables": executable_paths,
        "external_paths": external_paths,
        "external_presence": external_presence,
        "next_steps": [
            "Provide a real target FASTA export.",
            "Provide a real PDB or mmCIF structure for the chosen target/domain.",
            "Confirm compute backend before enabling non-dry-run model stages.",
        ],
    }
