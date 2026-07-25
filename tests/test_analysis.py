from pathlib import Path

import pandas as pd
import pytest

from insightdispatch.analysis import analyze_dataframe, load_csv
from insightdispatch.errors import DatasetError


def test_load_csv_strips_headers_and_applies_row_limit(tmp_path: Path) -> None:
    source = tmp_path / "sample.csv"
    source.write_text(" name , value \nA,1\nB,2\nC,3\n", encoding="utf-8")

    loaded = load_csv(source, max_rows=2)

    assert list(loaded.frame.columns) == ["name", "value"]
    assert loaded.frame.to_dict(orient="records") == [
        {"name": "A", "value": 1},
        {"name": "B", "value": 2},
    ]
    assert loaded.truncated is True


def test_no_row_limit_loads_all_rows(tmp_path: Path) -> None:
    source = tmp_path / "sample.csv"
    source.write_text("value\n1\n2\n3\n", encoding="utf-8")

    loaded = load_csv(source, max_rows=None)

    assert len(loaded.frame.index) == 3
    assert loaded.truncated is False


def test_duplicate_normalized_headers_are_rejected(tmp_path: Path) -> None:
    source = tmp_path / "sample.csv"
    source.write_text(" name,name \nA,B\n", encoding="utf-8")

    with pytest.raises(DatasetError, match="remain unique"):
        load_csv(source)


def test_exact_duplicate_and_empty_headers_are_rejected(tmp_path: Path) -> None:
    duplicate = tmp_path / "duplicate.csv"
    duplicate.write_text("name,name\nA,B\n", encoding="utf-8")
    with pytest.raises(DatasetError, match="remain unique"):
        load_csv(duplicate)

    empty = tmp_path / "empty-header.csv"
    empty.write_text("name,\nA,B\n", encoding="utf-8")
    with pytest.raises(DatasetError, match="non-empty header"):
        load_csv(empty)


@pytest.mark.parametrize(
    ("content", "field_counts"),
    [
        ("a,b\n1,2,3\n4,5,6\n", "3 fields; expected 2"),
        ("a,b\n1\n2,3\n", "1 field; expected 2"),
    ],
)
def test_malformed_row_width_is_rejected(
    tmp_path: Path,
    content: str,
    field_counts: str,
) -> None:
    source = tmp_path / "malformed.csv"
    source.write_text(content, encoding="utf-8")

    with pytest.raises(DatasetError, match=field_counts):
        load_csv(source)


def test_blank_lines_do_not_trigger_width_errors(tmp_path: Path) -> None:
    source = tmp_path / "blank-lines.csv"
    source.write_text("\n  \na,b\n\n   \n1,2\n", encoding="utf-8")

    loaded = load_csv(source)

    assert loaded.frame.to_dict(orient="records") == [{"a": 1, "b": 2}]


def test_invalid_delimiter_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(DatasetError, match="exactly one character"):
        load_csv(tmp_path / "sample.csv", delimiter="::")

    with pytest.raises(DatasetError, match="exactly one character"):
        load_csv(tmp_path / "sample.csv", delimiter="\n")


def test_analysis_profiles_quality_numeric_and_categories() -> None:
    frame = pd.DataFrame(
        {
            "team": ["North", "North", "South", None],
            "revenue": [10.0, 20.0, 30.0, None],
        }
    )

    summary = analyze_dataframe(frame, source_name="sales.csv")

    assert summary.processed_rows == 4
    assert summary.column_count == 2
    assert summary.missing_cells == 2
    assert summary.duplicate_rows == 0
    assert summary.columns[0].top_values[0].label == "North"
    assert summary.columns[0].top_values[0].count == 2
    assert summary.columns[1].numeric is not None
    assert summary.columns[1].numeric.mean == 20.0
    assert summary.columns[1].numeric.median == 20.0


def test_analysis_counts_duplicate_rows() -> None:
    frame = pd.DataFrame({"name": ["A", "A"], "value": [1, 1]})

    summary = analyze_dataframe(frame, source_name="duplicate.csv")

    assert summary.duplicate_rows == 1
