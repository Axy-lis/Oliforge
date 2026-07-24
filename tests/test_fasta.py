from __future__ import annotations

import pytest

from oliforge.exceptions import OliForgeError
from oliforge.fasta import validate_fasta


def test_validate_fasta_valid(tmp_path):
    fasta = tmp_path / "valid.fasta"
    fasta.write_text(">target one\nACDEFG\n", encoding="utf-8")

    report = validate_fasta(fasta)
    assert report["record_count"] == 1
    assert report["lengths"]["target"] == 6


def test_validate_fasta_empty_sequence_raises(tmp_path):
    fasta = tmp_path / "empty.fasta"
    fasta.write_text(">target\n", encoding="utf-8")

    with pytest.raises(OliForgeError, match="empty sequence"):
        validate_fasta(fasta)


def test_validate_fasta_invalid_characters_raises(tmp_path):
    fasta = tmp_path / "invalid.fasta"
    fasta.write_text(">target\nABC123\n", encoding="utf-8")

    with pytest.raises(OliForgeError, match="invalid characters"):
        validate_fasta(fasta)


def test_validate_fasta_duplicate_identifiers_raises(tmp_path):
    fasta = tmp_path / "duplicate.fasta"
    fasta.write_text(">target\nACD\n>target\nEFG\n", encoding="utf-8")

    with pytest.raises(OliForgeError, match="duplicate identifiers"):
        validate_fasta(fasta)


def test_validate_fasta_truncated_input_raises(tmp_path):
    fasta = tmp_path / "truncated.fasta"
    fasta.write_text("ACD\n", encoding="utf-8")

    with pytest.raises(OliForgeError, match="before header"):
        validate_fasta(fasta)
