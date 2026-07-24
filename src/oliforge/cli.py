"""Command-line entrypoint for OliForge."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any

from .audit import audit_environment
from .alphafold import import_alphafold_server_bundle
from .complex_prediction import plan_complex_prediction
from .config import load_target_config
from .exceptions import OliForgeError
from .fasta import validate_fasta
from .pdb_prep import prepare_target
from .proteinmpnn import plan_proteinmpnn_run
from .provenance import ManifestContext
from .report import render_report
from .residue_map import build_residue_map, residue_map_as_dict, write_residue_map
from .rfdiffusion import plan_rfdiffusion_run
from .structure import validate_structure


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="oliforge", description="OliForge scaffold CLI")
    parser.add_argument("--run-root", default="runs", help="Directory for run manifests and stage outputs.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    audit_parser = subparsers.add_parser("audit", help="Inspect local environment and tool availability.")
    audit_parser.add_argument("--json", action="store_true", help="Render output as JSON.")
    audit_parser.set_defaults(handler=handle_audit)

    import_parser = subparsers.add_parser(
        "import-alphafold-server",
        help="Import an AlphaFold Server bundle into the repository and create a target config.",
    )
    import_parser.add_argument("--bundle-dir", required=True, help="Path to the AlphaFold Server output bundle.")
    import_parser.add_argument("--target-id", required=True, help="Stable target identifier, for example alis.")
    import_parser.add_argument("--config-path", required=True, help="Target YAML config path to write.")
    import_parser.add_argument("--output-root", default="data/raw", help="Root directory for imported raw files.")
    import_parser.add_argument("--gene-id", default="", help="Gene identifier to store in the target config.")
    import_parser.add_argument("--protein-name", default="", help="Protein name to store in the target config.")
    import_parser.add_argument("--model-index", type=int, help="Explicit AlphaFold model index to import.")
    import_parser.add_argument("--json", action="store_true", help="Render output as JSON.")
    import_parser.set_defaults(handler=handle_import_alphafold_server)

    fasta_parser = subparsers.add_parser("validate-fasta", help="Validate a FASTA export.")
    fasta_parser.add_argument("path", help="Path to a FASTA file.")
    fasta_parser.add_argument("--json", action="store_true", help="Render output as JSON.")
    fasta_parser.set_defaults(handler=handle_validate_fasta)

    structure_parser = subparsers.add_parser("validate-structure", help="Validate a PDB or mmCIF structure.")
    structure_parser.add_argument("path", help="Path to a PDB or mmCIF file.")
    structure_parser.add_argument("--chain", dest="chain_id", help="Expected chain identifier.")
    structure_parser.add_argument("--json", action="store_true", help="Render output as JSON.")
    structure_parser.set_defaults(handler=handle_validate_structure)

    residue_parser = subparsers.add_parser("map-residues", help="Create an original-to-prepared residue map.")
    residue_parser.add_argument("path", help="Path to a PDB or mmCIF file.")
    residue_parser.add_argument("--chain", dest="chain_id", required=True, help="Chain identifier to map.")
    residue_parser.add_argument("--domain-start", type=int, help="Inclusive domain start in original numbering.")
    residue_parser.add_argument("--domain-end", type=int, help="Inclusive domain end in original numbering.")
    residue_parser.add_argument("--output", help="Optional output path for JSON or CSV residue map.")
    residue_parser.add_argument("--json", action="store_true", help="Render output as JSON.")
    residue_parser.set_defaults(handler=handle_map_residues)

    prepare_parser = subparsers.add_parser("prepare-target", help="Validate inputs and prepare a target bundle.")
    prepare_parser.add_argument("--target-config", required=True, help="YAML target config path.")
    prepare_parser.add_argument("--output-dir", help="Override prepared-target output directory.")
    prepare_parser.add_argument("--json", action="store_true", help="Render output as JSON.")
    prepare_parser.set_defaults(handler=handle_prepare_target)

    smoke_parser = subparsers.add_parser("smoke-run", help="Simulate downstream design stages.")
    smoke_parser.add_argument("--target-config", required=True, help="YAML target config path.")
    smoke_parser.add_argument("--dry-run", action="store_true", default=False, help="Require dry-run behavior.")
    smoke_parser.add_argument("--output-dir", help="Override smoke-run output directory.")
    smoke_parser.add_argument("--json", action="store_true", help="Render output as JSON.")
    smoke_parser.set_defaults(handler=handle_smoke_run)

    return parser


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def execute_with_manifest(args: argparse.Namespace) -> int:
    root = repo_root()
    run_root = (root / args.run_root).resolve()
    manifest = ManifestContext(
        command_name=args.command,
        arguments=sys.argv[1:],
        repo_root=root,
        run_root=run_root,
        config_path=Path(args.target_config).resolve() if hasattr(args, "target_config") else None,
    )
    run_dir = manifest.create_run_dir()

    try:
        result = args.handler(args, run_dir)
        if isinstance(result, dict):
            outputs = result.get("_outputs", [])
            if isinstance(outputs, list):
                manifest.outputs.extend(str(item) for item in outputs)
            inputs = result.get("_inputs", [])
            if isinstance(inputs, list):
                manifest.inputs.extend(str(item) for item in inputs)
        manifest_path = manifest.write_manifest(run_dir, status="success", result=_public_result(result))
        display_result = dict(_public_result(result))
        display_result["manifest"] = str(manifest_path.resolve())
        print(render_report(display_result, as_json=getattr(args, "json", False)))
        return 0
    except OliForgeError as exc:
        manifest_path = manifest.write_manifest(run_dir, status="failure", error=str(exc))
        error_message = f"{exc}\nmanifest: {manifest_path.resolve()}"
        print(error_message, file=sys.stderr)
        return 1


def _public_result(result: Any) -> dict[str, Any]:
    if not isinstance(result, dict):
        return {"result": result}
    return {key: value for key, value in result.items() if not key.startswith("_")}


def handle_audit(args: argparse.Namespace, run_dir: Path) -> dict[str, Any]:
    report = audit_environment(repo_root())
    return {"_outputs": [str(run_dir / "manifest.json")], **report}


def handle_import_alphafold_server(args: argparse.Namespace, run_dir: Path) -> dict[str, Any]:
    report = import_alphafold_server_bundle(
        args.bundle_dir,
        target_id=args.target_id,
        output_root=repo_root() / args.output_root,
        config_path=repo_root() / args.config_path,
        gene_id=args.gene_id,
        protein_name=args.protein_name,
        selected_model_index=args.model_index,
    )
    return {
        "_inputs": [args.bundle_dir],
        "_outputs": [
            report["sequence_path"],
            report["structure_path"],
            report["config_path"],
            report["metadata_path"],
            str(run_dir / "manifest.json"),
        ],
        **report,
    }


def handle_validate_fasta(args: argparse.Namespace, run_dir: Path) -> dict[str, Any]:
    report = validate_fasta(args.path)
    return {"_inputs": [args.path], "_outputs": [str(run_dir / "manifest.json")], **report}


def handle_validate_structure(args: argparse.Namespace, run_dir: Path) -> dict[str, Any]:
    report = validate_structure(args.path, chain_id=args.chain_id)
    return {"_inputs": [args.path], "_outputs": [str(run_dir / "manifest.json")], **report}


def handle_map_residues(args: argparse.Namespace, run_dir: Path) -> dict[str, Any]:
    entries = build_residue_map(
        args.path,
        chain_id=args.chain_id,
        domain_start=args.domain_start,
        domain_end=args.domain_end,
    )
    output_path = Path(args.output).resolve() if args.output else run_dir / "residue_map.json"
    written = write_residue_map(entries, output_path)
    return {
        "_inputs": [args.path],
        "_outputs": [str(written), str(run_dir / "manifest.json")],
        "chain_id": args.chain_id,
        "entry_count": len(entries),
        "output_path": str(written),
        "residues": residue_map_as_dict(entries),
    }


def handle_prepare_target(args: argparse.Namespace, run_dir: Path) -> dict[str, Any]:
    target = load_target_config(args.target_config)
    output_dir = Path(args.output_dir).resolve() if args.output_dir else repo_root() / "data" / "prepared" / target.identifier
    report = prepare_target(target, output_dir)
    return {
        "_inputs": [args.target_config, str(target.sequence_path), str(target.structure.path)],
        "_outputs": [
            report["prepared_summary"],
            report["prepared_pdb"],
            str(Path(report["output_dir"]) / "residue_map.json"),
            str(run_dir / "manifest.json"),
        ],
        "target_id": target.identifier,
        **report,
    }


def handle_smoke_run(args: argparse.Namespace, run_dir: Path) -> dict[str, Any]:
    if not args.dry_run:
        raise OliForgeError("smoke-run currently supports only --dry-run.")

    target = load_target_config(args.target_config)
    output_dir = Path(args.output_dir).resolve() if args.output_dir else run_dir / target.identifier
    output_dir.mkdir(parents=True, exist_ok=True)
    prepare_report = prepare_target(target, output_dir / "prepared_target")
    residue_map = build_residue_map(
        target.structure.path,
        chain_id=target.structure.chain_id,
        domain_start=target.structure.domain_start,
        domain_end=target.structure.domain_end,
    )
    rfdiffusion_report = plan_rfdiffusion_run(
        target,
        output_dir / "rfdiffusion",
        prepared_pdb=prepare_report["prepared_pdb"],
        residue_map=residue_map,
        repo_root=repo_root(),
    )
    proteinmpnn_report = plan_proteinmpnn_run(
        target,
        output_dir / "proteinmpnn",
        rfdiffusion_backbone_dir=rfdiffusion_report["expected_backbone_dir"],
        repo_root=repo_root(),
    )
    complex_report = plan_complex_prediction(
        target,
        output_dir / "complex_prediction",
        proteinmpnn_sequence_dir=proteinmpnn_report["expected_sequence_dir"],
    )
    return {
        "_inputs": [args.target_config],
        "_outputs": [
            prepare_report["prepared_summary"],
            prepare_report["prepared_pdb"],
            str(Path(prepare_report["output_dir"]) / "residue_map.json"),
            str(output_dir / "rfdiffusion" / "rfdiffusion_plan.json"),
            str(output_dir / "rfdiffusion" / "run_rfdiffusion.sh"),
            str(output_dir / "proteinmpnn" / "proteinmpnn_plan.json"),
            str(output_dir / "proteinmpnn" / "run_proteinmpnn.sh"),
            str(output_dir / "complex_prediction" / "complex_prediction_plan.json"),
            str(output_dir / "complex_prediction" / "run_colabfold_complexes.sh"),
            str(run_dir / "manifest.json"),
        ],
        "target_id": target.identifier,
        "dry_run": True,
        "readiness_report": prepare_report["readiness_report"],
        "output_dir": str(output_dir.resolve()),
        "stages": {
            "rfdiffusion": rfdiffusion_report,
            "proteinmpnn": proteinmpnn_report,
            "complex_prediction": complex_report,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return execute_with_manifest(args)


if __name__ == "__main__":
    raise SystemExit(main())
