from __future__ import annotations

import json

import pytest

from oliforge.config import HotspotConfig
from oliforge.exceptions import OliForgeError
from oliforge.hotspots import validate_hotspots
from oliforge.residue_map import build_residue_map, write_residue_map
from oliforge.structure import validate_structure, write_prepared_pdb


def test_validate_structure_clean_parse(tmp_path):
    pdb = tmp_path / "target.pdb"
    pdb.write_text(MINIMAL_PDB, encoding="utf-8")

    report = validate_structure(pdb, chain_id="A")
    assert report["chains"] == ["A"]
    assert report["residue_counts"]["A"] == 3


def test_validate_structure_missing_chain_raises(tmp_path):
    pdb = tmp_path / "target.pdb"
    pdb.write_text(MINIMAL_PDB, encoding="utf-8")

    with pytest.raises(OliForgeError, match="Chain B"):
        validate_structure(pdb, chain_id="B")


def test_validate_structure_unsupported_format_raises(tmp_path):
    file_path = tmp_path / "target.txt"
    file_path.write_text("nope", encoding="utf-8")

    with pytest.raises(OliForgeError, match="Unsupported structure format"):
        validate_structure(file_path)


def test_validate_structure_malformed_file_raises(tmp_path):
    pdb = tmp_path / "bad.pdb"
    pdb.write_text("NOT A PDB\n", encoding="utf-8")

    with pytest.raises(OliForgeError, match="No standard amino-acid residues"):
        validate_structure(pdb, chain_id="A")


def test_validate_structure_missing_residues_raises(tmp_path):
    pdb = tmp_path / "het_only.pdb"
    pdb.write_text(HETATM_ONLY_PDB, encoding="utf-8")

    with pytest.raises(OliForgeError, match="No standard amino-acid residues"):
        validate_structure(pdb, chain_id="A")


def test_build_residue_map_preserves_numbering_and_insertion_codes(tmp_path):
    pdb = tmp_path / "target.pdb"
    pdb.write_text(MINIMAL_PDB, encoding="utf-8")

    entries = build_residue_map(pdb, chain_id="A")
    assert [entry.original_residue_id for entry in entries] == ["10", "11A", "12"]
    assert [entry.prepared_residue_id for entry in entries] == ["1", "2", "3"]


def test_build_residue_map_supports_domain_crop(tmp_path):
    pdb = tmp_path / "target.pdb"
    pdb.write_text(MINIMAL_PDB, encoding="utf-8")

    entries = build_residue_map(pdb, chain_id="A", domain_start=11, domain_end=12)
    assert [entry.original_residue_id for entry in entries] == ["11A", "12"]


def test_hotspot_validation_rejects_unmapped_or_excluded_residues(tmp_path):
    pdb = tmp_path / "target.pdb"
    pdb.write_text(MINIMAL_PDB, encoding="utf-8")
    residue_map = build_residue_map(pdb, chain_id="A")

    with pytest.raises(OliForgeError, match="not present"):
        validate_hotspots([HotspotConfig(residue_id="99")], residue_map)

    with pytest.raises(OliForgeError, match="excluded"):
        validate_hotspots([HotspotConfig(residue_id="10")], residue_map, excluded_residues=["10"])


def test_write_residue_map_json(tmp_path):
    pdb = tmp_path / "target.pdb"
    pdb.write_text(MINIMAL_PDB, encoding="utf-8")
    entries = build_residue_map(pdb, chain_id="A")

    output_path = write_residue_map(entries, tmp_path / "residue_map.json")
    data = json.loads(output_path.read_text(encoding="utf-8"))
    assert len(data) == 3


def test_write_prepared_pdb_creates_chain_pdb(tmp_path):
    pdb = tmp_path / "target.pdb"
    pdb.write_text(MINIMAL_PDB, encoding="utf-8")

    output_path = write_prepared_pdb(pdb, chain_id="A", output_path=tmp_path / "prepared.pdb")
    text = output_path.read_text(encoding="utf-8")
    assert "GLY A  10" in text
    assert "SER A  11A" in text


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

HETATM_ONLY_PDB = """\
HETATM    1  O   HOH A 101      11.104  13.207   2.100  1.00 20.00           O
TER
END
"""
