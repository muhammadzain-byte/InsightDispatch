"""End-to-end InsightDispatch orchestration."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from insightdispatch.analysis import analyze_dataframe, load_csv
from insightdispatch.charting import create_chart
from insightdispatch.config import RuntimeSettings
from insightdispatch.discovery import resolve_csv
from insightdispatch.errors import OutputError
from insightdispatch.models import PipelineResult
from insightdispatch.providers import deliver_to_slack, generate_groq_report
from insightdispatch.reporting import combine_reports, render_local_report


@dataclass(frozen=True, slots=True)
class PipelineOptions:
    """User-selected pipeline behavior."""

    input_path: Path | None = None
    data_dir: Path = Path("data")
    output_dir: Path = Path("output")
    delimiter: str = ","
    max_rows: int | None = 100_000
    create_chart: bool = True
    use_ai: bool = False
    deliver_to_slack: bool = False
    include_category_values: bool = False


def run_pipeline(
    options: PipelineOptions,
    settings: RuntimeSettings,
    *,
    groq_client: Any | None = None,
    slack_client: Any | None = None,
) -> PipelineResult:
    """Analyze one CSV, persist artifacts, and run requested integrations."""

    settings.validate_for(
        use_ai=options.use_ai,
        deliver_to_slack=options.deliver_to_slack,
    )
    input_path = resolve_csv(options.input_path, options.data_dir)
    loaded = load_csv(
        input_path,
        delimiter=options.delimiter,
        max_rows=options.max_rows,
    )
    summary = analyze_dataframe(
        loaded.frame,
        source_name=input_path.name,
        truncated=loaded.truncated,
    )

    output_dir = options.output_dir.expanduser()
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise OutputError(f"Could not create output directory: {output_dir}") from exc

    safe_stem = _safe_stem(input_path.stem)
    chart_path = output_dir / f"{safe_stem}-chart.png"
    chart_path = create_chart(loaded.frame, chart_path) if options.create_chart else None

    report_text = render_local_report(summary, chart_path)
    if options.use_ai:
        assert settings.groq_api_key is not None
        ai_report = generate_groq_report(
            summary,
            api_key=settings.groq_api_key,
            model=settings.groq_model,
            include_category_values=options.include_category_values,
            client=groq_client,
        )
        report_text = combine_reports(report_text, ai_report)

    report_path = output_dir / f"{safe_stem}-report.md"
    try:
        report_path.write_text(report_text, encoding="utf-8", newline="\n")
    except OSError as exc:
        raise OutputError(f"Could not write report: {report_path.name}") from exc

    if options.deliver_to_slack:
        assert settings.slack_bot_token is not None
        assert settings.slack_channel_id is not None
        deliver_to_slack(
            report_text,
            token=settings.slack_bot_token,
            channel_id=settings.slack_channel_id,
            report_path=report_path,
            chart_path=chart_path,
            client=slack_client,
        )

    return PipelineResult(
        input_path=input_path,
        report_path=report_path.resolve(),
        chart_path=chart_path.resolve() if chart_path is not None else None,
        summary=summary,
        used_ai=options.use_ai,
        sent_to_slack=options.deliver_to_slack,
    )


def _safe_stem(value: str) -> str:
    sanitized = re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip(".-")
    return sanitized or "dataset"
