from __future__ import annotations

import json
import subprocess
import sys
import textwrap
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    env = {"PYTHONPATH": str(ROOT / "src")}
    return subprocess.run(
        [sys.executable, "-m", "oliforge.cli", *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def write_target_bundle(tmp_path: Path) -> Path:
    fasta = tmp_path / "target.fasta"
    structure = tmp_path / "target.pdb"
    config = tmp_path / "target.yaml"
    fasta.write_text(">target\nGSY\n", encoding="utf-8")
    structure.write_text(MINIMAL_PDB, encoding="utf-8")
    config.write_text(
        textwrap.dedent(
            f"""
            identifier: demo
            sequence_path: {fasta}
            structure:
              path: {structure}
              chain_id: A
            hotspots:
              - residue_id: "10"
            design:
              rfdiffusion:
                target_contig: A10-12
                binder_contig: 60-60
                num_designs: 1
              proteinmpnn:
                binder_chain_id: B
                sequences_per_backbone: 1
                sampling_temp: "0.1"
            """
        ).strip()
        + "\n",
        encoding="utf-8",
    )
    return config


def test_cli_validate_fasta_success(tmp_path):
    fasta = tmp_path / "target.fasta"
    fasta.write_text(">target\nACDEFG\n", encoding="utf-8")
    result = run_cli("validate-fasta", str(fasta), "--json")

    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["record_count"] == 1
    assert payload["manifest"].endswith("manifest.json")


def test_cli_prepare_target_success(tmp_path):
    config = write_target_bundle(tmp_path)
    output_dir = tmp_path / "prepared"
    result = run_cli("prepare-target", "--target-config", str(config), "--output-dir", str(output_dir), "--json")

    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["target_id"] == "demo"
    assert (output_dir / "prepared_target.json").exists()
    assert (output_dir / "residue_map.json").exists()


def test_cli_smoke_run_dry_run_success(tmp_path):
    config = write_target_bundle(tmp_path)
    output_dir = tmp_path / "smoke"
    result = run_cli("smoke-run", "--target-config", str(config), "--output-dir", str(output_dir), "--dry-run", "--json")

    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["dry_run"] is True
    assert payload["readiness_report"]["design_ready"] is True
    assert (output_dir / "rfdiffusion" / "rfdiffusion_plan.json").exists()
    assert (output_dir / "rfdiffusion" / "run_rfdiffusion.sh").exists()


def test_cli_smoke_run_requires_dry_run(tmp_path):
    config = write_target_bundle(tmp_path)
    result = run_cli("smoke-run", "--target-config", str(config))

    assert result.returncode == 1
    assert "only --dry-run" in result.stderr


def test_cli_import_alphafold_server_success(tmp_path):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "demo_job_request.json").write_text(
        json.dumps(
            [
                {
                    "name": "Demo",
                    "sequences": [{"proteinChain": {"sequence": "ACD", "count": 1, "useStructureTemplate": True}}],
                }
            ]
        ),
        encoding="utf-8",
    )
    (bundle / "demo_summary_confidences_0.json").write_text(
        json.dumps(
            {
                "ranking_score": 0.8,
                "ptm": 0.8,
                "fraction_disordered": 0.1,
                "has_clash": 0.0,
            }
        ),
        encoding="utf-8",
    )
    (bundle / "demo_model_0.cif").write_text("data_demo\n", encoding="utf-8")
    (bundle / "demo_full_data_0.json").write_text("{}", encoding="utf-8")
    config_path = tmp_path / "configs" / "alis.yaml"

    result = run_cli(
        "import-alphafold-server",
        "--bundle-dir",
        str(bundle),
        "--target-id",
        "alis",
        "--config-path",
        str(config_path),
        "--output-root",
        str(tmp_path / "raw"),
        "--json",
    )

    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["target_id"] == "alis"
    assert config_path.exists()


MINIMAL_PDB = """\
ATOM      1  N   GLY A  10      11.104  13.207   2.100  1.00 20.00           N
ATOM      2  CA  GLY A  10      12.560  13.307   2.100  1.00 20.00           C
ATOM      3  N   SER A  11A     13.104  14.207   2.100  1.00 20.00           N
ATOM      4  CA  SER A  11A     14.560  14.307   2.100  1.00 20.00           C
ATOM      5  N   TYR A  12      15.104  15.207   2.100  1.00 20.00           N
ATOM      6  CA  TYR A  12      16.560  15.307   2.100  1.00 20.00           C
TER
END
"""
