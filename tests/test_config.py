from __future__ import annotations

import textwrap

import pytest

from oliforge.config import load_project_config, load_target_config
from oliforge.exceptions import OliForgeError


def write_file(path, content: str) -> None:
    path.write_text(textwrap.dedent(content).strip() + "\n", encoding="utf-8")


def test_load_target_config_valid(tmp_path):
    fasta = tmp_path / "target.fasta"
    pdb = tmp_path / "target.pdb"
    fasta.write_text(">x\nACD\n", encoding="utf-8")
    pdb.write_text(MINIMAL_PDB, encoding="utf-8")
    config = tmp_path / "target.yaml"
    write_file(
        config,
        f"""
        identifier: demo
        sequence_path: {fasta}
        structure:
          path: {pdb}
          chain_id: A
        hotspots:
          - residue_id: "10"
        """,
    )

    loaded = load_target_config(config)
    assert loaded.identifier == "demo"
    assert loaded.structure.chain_id == "A"
    assert loaded.hotspots[0].residue_id == "10"


def test_load_target_config_missing_path_raises(tmp_path):
    config = tmp_path / "bad.yaml"
    write_file(
        config,
        """
        identifier: demo
        sequence_path: missing.fasta
        structure:
          path: missing.pdb
          chain_id: A
        """,
    )

    with pytest.raises(OliForgeError, match="sequence_path does not exist"):
        load_target_config(config)


def test_load_project_config_supports_multiple_targets(tmp_path):
    first = tmp_path / "first.yaml"
    second = tmp_path / "second.yaml"
    first.write_text("identifier: first\nsequence_path: one.fasta\nstructure:\n  path: one.pdb\n  chain_id: A\n", encoding="utf-8")
    second.write_text("identifier: second\nsequence_path: two.fasta\nstructure:\n  path: two.pdb\n  chain_id: A\n", encoding="utf-8")
    project = tmp_path / "project.yaml"
    write_file(
        project,
        f"""
        project_name: demo
        target_configs:
          - {first}
          - {second}
        """,
    )

    loaded = load_project_config(project)
    assert len(loaded.target_configs) == 2


def test_invalid_hotspot_schema_raises(tmp_path):
    fasta = tmp_path / "target.fasta"
    pdb = tmp_path / "target.pdb"
    fasta.write_text(">x\nACD\n", encoding="utf-8")
    pdb.write_text(MINIMAL_PDB, encoding="utf-8")
    config = tmp_path / "bad_hotspot.yaml"
    write_file(
        config,
        f"""
        identifier: demo
        sequence_path: {fasta}
        structure:
          path: {pdb}
          chain_id: A
        hotspots:
          - {{}}
        """,
    )

    with pytest.raises(OliForgeError, match="hotspot residue_id is required"):
        load_target_config(config)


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
