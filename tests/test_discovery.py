from pathlib import Path

import pytest

from insightdispatch.discovery import resolve_csv
from insightdispatch.errors import DatasetError


def test_explicit_csv_path_wins(tmp_path: Path) -> None:
    selected = tmp_path / "chosen.csv"
    selected.write_text("value\n1\n", encoding="utf-8")
    (tmp_path / "other.csv").write_text("value\n2\n", encoding="utf-8")

    assert resolve_csv(selected, tmp_path) == selected.resolve()


def test_discovers_exactly_one_csv_case_insensitively(tmp_path: Path) -> None:
    selected = tmp_path / "DATA.CSV"
    selected.write_text("value\n1\n", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("not data", encoding="utf-8")

    assert resolve_csv(None, tmp_path) == selected.resolve()


def test_multiple_csvs_require_explicit_choice(tmp_path: Path) -> None:
    (tmp_path / "z.csv").write_text("value\n1\n", encoding="utf-8")
    (tmp_path / "A.csv").write_text("value\n2\n", encoding="utf-8")

    with pytest.raises(DatasetError, match=r"A\.csv, z\.csv"):
        resolve_csv(None, tmp_path)


def test_missing_directory_is_actionable(tmp_path: Path) -> None:
    with pytest.raises(DatasetError, match="Data directory not found"):
        resolve_csv(None, tmp_path / "missing")


def test_explicit_non_csv_is_rejected(tmp_path: Path) -> None:
    text_file = tmp_path / "notes.txt"
    text_file.write_text("hello", encoding="utf-8")

    with pytest.raises(DatasetError, match=r"Expected a \.csv"):
        resolve_csv(text_file, tmp_path)
