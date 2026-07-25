from pathlib import Path

import pytest

from insightdispatch.cli import main


def test_cli_runs_local_analysis(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = tmp_path / "sales.csv"
    source.write_text("region,revenue\nNorth,10\nSouth,20\n", encoding="utf-8")
    output = tmp_path / "reports"

    exit_code = main([str(source), "--output-dir", str(output), "--no-chart"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "Rows processed: 2" in captured.out
    assert (output / "sales-report.md").is_file()


def test_cli_reports_missing_data_without_traceback(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main(["--data-dir", str(tmp_path / "missing"), "--no-chart"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "Data directory not found" in captured.err
    assert "Traceback" not in captured.err


def test_category_sharing_requires_ai() -> None:
    with pytest.raises(SystemExit) as error:
        main(["dataset.csv", "--share-category-values"])

    assert error.value.code == 2
