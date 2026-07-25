"""Deterministic local chart generation."""

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from insightdispatch.errors import OutputError


def create_chart(frame: pd.DataFrame, output_path: Path) -> Path | None:
    """Create one useful chart based on the first eligible sorted columns.

    A categorical/numeric pair produces a mean-by-category bar chart. Numeric-
    only data produces a histogram, and categorical-only data produces a count
    chart. Empty or entirely missing data produces no chart.
    """

    all_numeric_columns = set(frame.select_dtypes(include="number").columns)
    numeric_columns = sorted(
        (name for name in all_numeric_columns if not _finite_numeric_values(frame[name]).empty),
        key=str.casefold,
    )
    categorical_columns = sorted(
        (
            name
            for name in frame.columns
            if name not in all_numeric_columns and frame[name].notna().any()
        ),
        key=str.casefold,
    )

    if not numeric_columns and not categorical_columns:
        return None

    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise OutputError(f"Could not create chart directory: {output_path.parent}") from exc

    figure, axis = plt.subplots(figsize=(11, 6.5))
    try:
        if numeric_columns and categorical_columns:
            category = categorical_columns[0]
            numeric = numeric_columns[0]
            finite_values = _finite_numeric_values(frame[numeric])
            paired_values = frame.loc[finite_values.index, [category]].copy()
            paired_values[numeric] = finite_values
            paired_values = paired_values.dropna(subset=[category])
            if paired_values.empty:
                _numeric_chart(frame, numeric=numeric, axis=axis)
            else:
                _category_numeric_chart(
                    paired_values,
                    category=category,
                    numeric=numeric,
                    axis=axis,
                )
        elif numeric_columns:
            _numeric_chart(frame, numeric=numeric_columns[0], axis=axis)
        else:
            _category_chart(frame, category=categorical_columns[0], axis=axis)

        figure.patch.set_facecolor("#f8fafc")
        axis.set_facecolor("#ffffff")
        axis.grid(axis="x", color="#e2e8f0", linewidth=0.8)
        axis.set_axisbelow(True)
        figure.tight_layout()
        figure.savefig(output_path, dpi=160, bbox_inches="tight")
    except (OSError, ValueError, TypeError) as exc:
        raise OutputError(f"Could not create chart: {output_path.name}") from exc
    finally:
        plt.close(figure)

    return output_path


def _category_numeric_chart(
    frame: pd.DataFrame,
    *,
    category: str,
    numeric: str,
    axis: plt.Axes,
) -> None:
    plot_data = frame[[category, numeric]].dropna()
    grouped = plot_data.groupby(category, dropna=True)[numeric].mean().nlargest(10).sort_values()
    labels = [_axis_label(value) for value in grouped.index]
    axis.barh(labels, grouped.values, color="#0f766e")
    axis.set_title(f"Average {numeric} by {category}", loc="left", weight="bold")
    axis.set_xlabel(f"Average {numeric}")
    axis.set_ylabel(category)


def _numeric_chart(frame: pd.DataFrame, *, numeric: str, axis: plt.Axes) -> None:
    values = _finite_numeric_values(frame[numeric])
    bins = min(20, max(5, int(len(values.index) ** 0.5)))
    axis.hist(values, bins=bins, color="#0f766e", edgecolor="#ffffff")
    axis.set_title(f"Distribution of {numeric}", loc="left", weight="bold")
    axis.set_xlabel(numeric)
    axis.set_ylabel("Frequency")


def _category_chart(frame: pd.DataFrame, *, category: str, axis: plt.Axes) -> None:
    counts = frame[category].dropna().astype(str).value_counts().head(10).sort_values()
    axis.barh([_axis_label(value) for value in counts.index], counts.values, color="#0f766e")
    axis.set_title(f"Most common {category} values", loc="left", weight="bold")
    axis.set_xlabel("Rows")
    axis.set_ylabel(category)


def _axis_label(value: object) -> str:
    label = " ".join(str(value).split())
    return label if len(label) <= 36 else label[:35] + "…"


def _finite_numeric_values(series: pd.Series) -> pd.Series:
    values = pd.to_numeric(series, errors="coerce").dropna()
    return values[values.map(_is_finite_number)]


def _is_finite_number(value: object) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False
