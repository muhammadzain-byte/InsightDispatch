"""Local CSV loading and descriptive analysis."""

import csv
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from pandas.errors import EmptyDataError, ParserError

from insightdispatch.errors import DatasetError
from insightdispatch.models import (
    CategoryValue,
    ColumnSummary,
    DatasetSummary,
    NumericStatistics,
)

TOP_CATEGORY_LIMIT = 5
DISPLAY_VALUE_LIMIT = 80


@dataclass(slots=True)
class LoadedDataset:
    """A normalized dataframe and whether the configured row cap was reached."""

    frame: pd.DataFrame
    truncated: bool


def load_csv(path: Path, *, delimiter: str = ",", max_rows: int | None = 100_000) -> LoadedDataset:
    """Load and normalize a CSV, optionally limiting rows for predictable memory use."""

    if max_rows is not None and max_rows < 1:
        raise DatasetError("max_rows must be at least 1 or None.")
    if len(delimiter) != 1 or delimiter in {"\r", "\n", "\0"}:
        raise DatasetError("The CSV delimiter must be exactly one character.")

    normalized_columns = _validated_headers(path, delimiter)
    rows_to_read = max_rows + 1 if max_rows is not None else None
    try:
        frame = pd.read_csv(path, sep=delimiter, nrows=rows_to_read, encoding="utf-8-sig")
    except EmptyDataError as exc:
        raise DatasetError(f"CSV file is empty: {path.name}") from exc
    except UnicodeDecodeError as exc:
        raise DatasetError(
            f"Could not decode {path.name} as UTF-8. Convert it to UTF-8 and try again."
        ) from exc
    except ParserError as exc:
        raise DatasetError(
            f"Could not parse {path.name}. Check its delimiter and quoting."
        ) from exc
    except OSError as exc:
        raise DatasetError(f"Could not read CSV file: {path.name}") from exc

    truncated = max_rows is not None and len(frame.index) > max_rows
    if truncated:
        frame = frame.iloc[:max_rows].copy()

    frame.columns = normalized_columns
    return LoadedDataset(frame=frame, truncated=truncated)


def _validated_headers(path: Path, delimiter: str) -> list[str]:
    """Validate record widths before pandas can silently reshape malformed rows."""

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            record_lines: list[str] = []

            def tracked_lines():
                for line in handle:
                    record_lines.append(line)
                    yield line

            reader = csv.reader(tracked_lines(), delimiter=delimiter, strict=True)
            while True:
                header = next(reader)
                raw_header = "".join(record_lines)
                record_lines.clear()
                if raw_header.strip():
                    break

            expected_fields = len(header)
            for row in reader:
                raw_record = "".join(record_lines)
                record_lines.clear()
                if not raw_record.strip():
                    continue
                if len(row) != expected_fields:
                    field_label = "field" if len(row) == 1 else "fields"
                    raise DatasetError(
                        f"CSV record ending on line {reader.line_num} has "
                        f"{len(row)} {field_label}; "
                        f"expected {expected_fields} based on the header."
                    )
    except StopIteration as exc:
        raise DatasetError(f"CSV file is empty: {path.name}") from exc
    except UnicodeDecodeError as exc:
        raise DatasetError(
            f"Could not decode {path.name} as UTF-8. Convert it to UTF-8 and try again."
        ) from exc
    except csv.Error as exc:
        raise DatasetError(
            f"Could not parse {path.name}. Check its delimiter and quoting."
        ) from exc
    except OSError as exc:
        raise DatasetError(f"Could not read CSV file: {path.name}") from exc

    normalized_columns = [column.strip() for column in header]
    if any(not column for column in normalized_columns):
        raise DatasetError("Every CSV column must have a non-empty header.")

    header_counts = Counter(normalized_columns)
    duplicates = sorted(
        (column for column, count in header_counts.items() if count > 1),
        key=str.casefold,
    )
    if duplicates:
        raise DatasetError(
            "Column names must remain unique after whitespace is removed: " + ", ".join(duplicates)
        )
    return normalized_columns


def analyze_dataframe(
    frame: pd.DataFrame,
    *,
    source_name: str,
    truncated: bool = False,
) -> DatasetSummary:
    """Produce deterministic descriptive statistics without external services."""

    columns: list[ColumnSummary] = []
    for name in frame.columns:
        series = frame[name]
        numeric = _numeric_statistics(series) if pd.api.types.is_numeric_dtype(series) else None
        top_values = () if numeric is not None else _top_values(series)
        columns.append(
            ColumnSummary(
                name=name,
                dtype=str(series.dtype),
                missing_count=int(series.isna().sum()),
                unique_count=int(series.nunique(dropna=True)),
                numeric=numeric,
                top_values=top_values,
            )
        )

    return DatasetSummary(
        source_name=source_name,
        processed_rows=len(frame.index),
        column_count=len(frame.columns),
        duplicate_rows=int(frame.duplicated().sum()),
        missing_cells=int(frame.isna().sum().sum()),
        truncated=truncated,
        columns=tuple(columns),
    )


def _numeric_statistics(series: pd.Series) -> NumericStatistics:
    values = series.dropna()
    values = values[values.map(_is_finite_number)]
    return NumericStatistics(
        count=int(values.count()),
        mean=_finite_float(values.mean()) if not values.empty else None,
        median=_finite_float(values.median()) if not values.empty else None,
        standard_deviation=_finite_float(values.std()) if len(values.index) > 1 else None,
        minimum=_finite_float(values.min()) if not values.empty else None,
        maximum=_finite_float(values.max()) if not values.empty else None,
    )


def _top_values(series: pd.Series) -> tuple[CategoryValue, ...]:
    counts = series.dropna().astype(str).value_counts().head(TOP_CATEGORY_LIMIT)
    return tuple(
        CategoryValue(label=_shorten(label), count=int(count)) for label, count in counts.items()
    )


def _finite_float(value: object) -> float | None:
    try:
        converted = float(value)
    except (TypeError, ValueError):
        return None
    return converted if math.isfinite(converted) else None


def _is_finite_number(value: object) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _shorten(value: str) -> str:
    compact = " ".join(value.split())
    if len(compact) <= DISPLAY_VALUE_LIMIT:
        return compact
    return compact[: DISPLAY_VALUE_LIMIT - 1] + "…"
