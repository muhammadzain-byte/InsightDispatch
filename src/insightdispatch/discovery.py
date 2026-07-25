"""Predictable CSV input discovery."""

from pathlib import Path

from insightdispatch.errors import DatasetError


def resolve_csv(input_path: Path | None, data_dir: Path) -> Path:
    """Resolve one CSV input without relying on filesystem enumeration order.

    An explicit path always wins. Automatic discovery succeeds only when the
    data directory contains exactly one CSV, preventing accidental analysis of
    a different file when a second dataset is added later.
    """

    if input_path is not None:
        candidate = input_path.expanduser()
        if not candidate.is_file():
            raise DatasetError(f"CSV file not found: {candidate}")
        if candidate.suffix.casefold() != ".csv":
            raise DatasetError(f"Expected a .csv file: {candidate}")
        return candidate.resolve()

    directory = data_dir.expanduser()
    if not directory.is_dir():
        raise DatasetError(
            f"Data directory not found: {directory}. Pass a CSV path or create the directory."
        )

    candidates = sorted(
        (
            path
            for path in directory.iterdir()
            if path.is_file() and path.suffix.casefold() == ".csv"
        ),
        key=lambda path: (path.name.casefold(), path.name),
    )
    if not candidates:
        raise DatasetError(f"No CSV files found in {directory}.")
    if len(candidates) > 1:
        names = ", ".join(path.name for path in candidates[:5])
        remainder = len(candidates) - 5
        suffix = f" (and {remainder} more)" if remainder > 0 else ""
        raise DatasetError(
            f"Multiple CSV files found. Pass the intended file explicitly: {names}{suffix}."
        )
    return candidates[0].resolve()
