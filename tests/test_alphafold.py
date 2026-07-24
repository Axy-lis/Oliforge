from __future__ import annotations

import json
from pathlib import Path

import yaml

from oliforge.alphafold import discover_alphafold_server_bundle, import_alphafold_server_bundle


def test_discover_bundle_reads_sequence_and_summaries(tmp_path: Path):
    bundle = make_bundle(tmp_path)
    discovered = discover_alphafold_server_bundle(bundle)

    assert discovered["sequence"] == "ACD"
    assert len(discovered["summaries"]) == 2


def test_import_bundle_selects_highest_ranking_score_and_writes_config(tmp_path: Path):
    bundle = make_bundle(tmp_path / "bundle")
    output_root = tmp_path / "repo_raw"
    config_path = tmp_path / "configs" / "alis.yaml"

    report = import_alphafold_server_bundle(
        bundle,
        target_id="alis",
        output_root=output_root,
        config_path=config_path,
        gene_id="GENE1",
        protein_name="ALIS",
    )

    assert report["selected_model_index"] == 1
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    assert config["identifier"] == "alis"
    assert config["hotspots"] == []
    assert Path(config["sequence_path"]).exists()
    assert Path(config["structure"]["path"]).exists()


def make_bundle(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    (path / "demo_job_request.json").write_text(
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
    for index, score in [(0, 0.5), (1, 0.9)]:
        (path / f"demo_summary_confidences_{index}.json").write_text(
            json.dumps(
                {
                    "ranking_score": score,
                    "ptm": score,
                    "fraction_disordered": 0.0,
                    "has_clash": 0.0,
                }
            ),
            encoding="utf-8",
        )
        (path / f"demo_model_{index}.cif").write_text(f"data_demo_{index}\n", encoding="utf-8")
        (path / f"demo_full_data_{index}.json").write_text("{}", encoding="utf-8")
    return path
