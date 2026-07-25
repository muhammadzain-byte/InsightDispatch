"""Typed data models shared across the analysis pipeline."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class NumericStatistics:
    """Descriptive statistics for one numeric column."""

    count: int
    mean: float | None
    median: float | None
    standard_deviation: float | None
    minimum: float | None
    maximum: float | None


@dataclass(frozen=True, slots=True)
class CategoryValue:
    """A category label and the number of times it appears."""

    label: str
    count: int


@dataclass(frozen=True, slots=True)
class ColumnSummary:
    """Quality and distribution information for one column."""

    name: str
    dtype: str
    missing_count: int
    unique_count: int
    numeric: NumericStatistics | None = None
    top_values: tuple[CategoryValue, ...] = ()


@dataclass(frozen=True, slots=True)
class DatasetSummary:
    """A serializable statistical view of a loaded dataset."""

    source_name: str
    processed_rows: int
    column_count: int
    duplicate_rows: int
    missing_cells: int
    truncated: bool
    columns: tuple[ColumnSummary, ...]

    @property
    def numeric_columns(self) -> tuple[ColumnSummary, ...]:
        """Return columns that contain numeric statistics."""

        return tuple(column for column in self.columns if column.numeric is not None)

    @property
    def categorical_columns(self) -> tuple[ColumnSummary, ...]:
        """Return columns with locally calculated leading values."""

        return tuple(column for column in self.columns if column.top_values)


@dataclass(frozen=True, slots=True)
class PipelineResult:
    """Artifacts and status produced by a successful pipeline run."""

    input_path: Path
    report_path: Path
    chart_path: Path | None
    summary: DatasetSummary
    used_ai: bool
    sent_to_slack: bool
