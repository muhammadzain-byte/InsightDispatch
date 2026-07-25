from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from insightdispatch.analysis import analyze_dataframe
from insightdispatch.errors import ConfigurationError, IntegrationError
from insightdispatch.providers import SLACK_TEXT_LIMIT, deliver_to_slack, generate_groq_report


class FakeCompletions:
    def __init__(self, content: str = "Executive summary") -> None:
        self.content = content
        self.request = None

    def create(self, **kwargs):
        self.request = kwargs
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=self.content))]
        )


class FakeGroqClient:
    def __init__(self, content: str = "Executive summary") -> None:
        self.completions = FakeCompletions(content)
        self.chat = SimpleNamespace(completions=self.completions)


class FakeSlackClient:
    def __init__(self) -> None:
        self.messages = []
        self.uploads = []

    def chat_postMessage(self, **kwargs) -> None:
        self.messages.append(kwargs)

    def files_upload_v2(self, **kwargs) -> None:
        self.uploads.append(kwargs)


def _summary():
    return analyze_dataframe(
        pd.DataFrame({"segment": ["Private label"], "value": [10]}),
        source_name="test.csv",
    )


def test_groq_adapter_uses_selected_model_and_hides_categories() -> None:
    client = FakeGroqClient("## Executive summary\nEvidence-based result.")

    report = generate_groq_report(
        _summary(),
        api_key="gsk-secret",
        model="chosen-model",
        client=client,
    )

    assert "Evidence-based" in report
    assert client.completions.request["model"] == "chosen-model"
    assert "Private label" not in client.completions.request["messages"][0]["content"]


def test_groq_adapter_rejects_empty_response() -> None:
    with pytest.raises(IntegrationError, match="empty report"):
        generate_groq_report(
            _summary(),
            api_key="gsk-secret",
            model="chosen-model",
            client=FakeGroqClient(" "),
        )


def test_groq_error_never_contains_key() -> None:
    class BrokenCompletions:
        def create(self, **kwargs):
            raise RuntimeError("request rejected for gsk-super-secret")

    client = SimpleNamespace(chat=SimpleNamespace(completions=BrokenCompletions()))

    with pytest.raises(IntegrationError) as error:
        generate_groq_report(
            _summary(),
            api_key="gsk-super-secret",
            model="chosen-model",
            client=client,
        )
    assert "gsk-super-secret" not in str(error.value)


def test_slack_adapter_posts_report_and_chart(tmp_path: Path) -> None:
    report_path = tmp_path / "report.md"
    report_path.write_text("Report", encoding="utf-8")
    chart_path = tmp_path / "chart.png"
    chart_path.write_bytes(b"image")
    client = FakeSlackClient()

    deliver_to_slack(
        "Short report",
        token="xoxb-secret",
        channel_id="C123",
        report_path=report_path,
        chart_path=chart_path,
        client=client,
    )

    assert client.messages[0]["channel"] == "C123"
    assert client.messages[0]["mrkdwn"] is False
    assert len(client.uploads) == 1
    assert client.uploads[0]["file"] == str(chart_path)


def test_long_slack_report_is_uploaded(tmp_path: Path) -> None:
    report_path = tmp_path / "report.md"
    report_path.write_text("full report", encoding="utf-8")
    client = FakeSlackClient()

    deliver_to_slack(
        "x" * (SLACK_TEXT_LIMIT + 1),
        token="xoxb-secret",
        channel_id="C123",
        report_path=report_path,
        client=client,
    )

    assert len(client.messages[0]["text"]) < SLACK_TEXT_LIMIT
    assert client.uploads[0]["file"] == str(report_path)


def test_invalid_slack_token_does_not_echo_value(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError) as error:
        deliver_to_slack(
            "Report",
            token="plain-secret-token",
            channel_id="C123",
            report_path=tmp_path / "report.md",
            client=FakeSlackClient(),
        )
    assert "plain-secret-token" not in str(error.value)


def test_slack_provider_error_is_sanitized(tmp_path: Path) -> None:
    class SlackFailure(Exception):
        def __init__(self) -> None:
            super().__init__("xoxb-super-secret rejected")
            self.response = {"error": "invalid_auth"}

    class BrokenSlackClient:
        def chat_postMessage(self, **kwargs) -> None:
            raise SlackFailure

    with pytest.raises(IntegrationError) as error:
        deliver_to_slack(
            "Report",
            token="xoxb-super-secret",
            channel_id="C123",
            report_path=tmp_path / "report.md",
            client=BrokenSlackClient(),
        )

    assert "invalid_auth" in str(error.value)
    assert "xoxb-super-secret" not in str(error.value)
