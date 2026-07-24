"""Run manifest helpers."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import platform
import sys
from typing import Any

from . import __version__


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def hash_file(path: str | Path) -> str | None:
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        return None
    digest = sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(8192), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(slots=True)
class ManifestContext:
    command_name: str
    arguments: list[str]
    repo_root: Path
    run_root: Path
    config_path: Path | None = None
    inputs: list[str] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    def create_run_dir(self) -> Path:
        run_dir = self.run_root / f"{utc_timestamp()}-{self.command_name}"
        run_dir.mkdir(parents=True, exist_ok=True)
        return run_dir

    def write_manifest(
        self,
        run_dir: Path,
        *,
        status: str,
        result: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> Path:
        manifest = {
            "command_name": self.command_name,
            "arguments": self.arguments,
            "status": status,
            "repo_root": str(self.repo_root),
            "timestamp_utc": utc_timestamp(),
            "oliforge_version": __version__,
            "python_version": sys.version,
            "platform": platform.platform(),
            "config_path": str(self.config_path) if self.config_path else None,
            "config_sha256": hash_file(self.config_path) if self.config_path else None,
            "inputs": self.inputs,
            "outputs": self.outputs,
            "result": result,
            "error": error,
            "extra": self.extra,
        }
        manifest_path = run_dir / "manifest.json"
        with manifest_path.open("w", encoding="utf-8") as handle:
            json.dump(manifest, handle, indent=2)
        return manifest_path
