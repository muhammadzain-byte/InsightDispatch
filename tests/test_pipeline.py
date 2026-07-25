from pathlib import Path
from types import SimpleNamespace

from insightdispatch.config import RuntimeSettings
from insightdispatch.pipeline import PipelineOptions, run_pipeline


class FakeCompletions:
    def create(self, **kwargs):
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content="### Executive summary\nThe aggregate profile is complete."
                    )
                )
            ]
        )


class FakeSlackClient:
    def __init__(self) -> None:
        self.messages = []
        self.uploads = []

    def chat_postMessage(self, **kwargs) -> None:
        self.messages.append(kwargs)

    def files_upload_v2(self, **kwargs) -> None:
        self.uploads.append(kwargs)


def _write_csv(path: Path) -> None:
    path.write_text(
        "region,revenue\nNorth,120\nSouth,95\nNorth,140\n",
        encoding="utf-8",
    )


def test_local_pipeline_creates_report_without_network(tmp_path: Path) -> None:
    source = tmp_path / "Quarterly Sales.csv"
    _write_csv(source)

    result = run_pipeline(
        PipelineOptions(
            input_path=source,
            output_dir=tmp_path / "artifacts",
            create_chart=False,
        ),
        RuntimeSettings.load(environ={}),
    )

    assert result.report_path.name == "Quarterly-Sales-report.md"
    assert result.report_path.is_file()
    assert result.chart_path is None
    assert result.used_ai is False
    assert "Rows analyzed: **3**" in result.report_path.read_text(encoding="utf-8")


def test_pipeline_creates_png_chart(tmp_path: Path) -> None:
    source = tmp_path / "sales.csv"
    _write_csv(source)

    result = run_pipeline(
        PipelineOptions(input_path=source, output_dir=tmp_path / "artifacts"),
        RuntimeSettings.load(environ={}),
    )

    assert result.chart_path is not None
    assert result.chart_path.is_file()
    assert result.chart_path.stat().st_size > 1_000


def test_pipeline_skips_chart_when_numeric_values_are_not_finite(tmp_path: Path) -> None:
    source = tmp_path / "non-finite.csv"
    source.write_text("value\ninf\n-inf\n", encoding="utf-8")

    result = run_pipeline(
        PipelineOptions(input_path=source, output_dir=tmp_path / "artifacts"),
        RuntimeSettings.load(environ={}),
    )

    assert result.chart_path is None
    report = result.report_path.read_text(encoding="utf-8")
    assert "Chart: **Not generated**" in report
    assert "| value | 0 | — | — | — | — | — |" in report


def test_pipeline_can_use_fake_remote_integrations(tmp_path: Path) -> None:
    source = tmp_path / "sales.csv"
    _write_csv(source)
    groq_client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    slack_client = FakeSlackClient()
    settings = RuntimeSettings.load(
        environ={
            "GROQ_API_KEY": "gsk-secret",
            "SLACK_BOT_TOKEN": "xoxb-secret",
            "SLACK_CHANNEL_ID": "C123",
        }
    )

    result = run_pipeline(
        PipelineOptions(
            input_path=source,
            output_dir=tmp_path / "artifacts",
            create_chart=False,
            use_ai=True,
            deliver_to_slack=True,
        ),
        settings,
        groq_client=groq_client,
        slack_client=slack_client,
    )

    assert result.used_ai is True
    assert result.sent_to_slack is True
    assert "AI-assisted executive brief" in result.report_path.read_text(encoding="utf-8")
    assert len(slack_client.messages) == 1
