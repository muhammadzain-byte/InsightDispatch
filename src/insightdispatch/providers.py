"""Optional Groq and Slack integrations, imported only when requested."""

import re
from pathlib import Path
from typing import Any

from insightdispatch.errors import ConfigurationError, IntegrationError
from insightdispatch.models import DatasetSummary
from insightdispatch.reporting import build_ai_prompt

SLACK_TEXT_LIMIT = 35_000


def generate_groq_report(
    summary: DatasetSummary,
    *,
    api_key: str,
    model: str,
    include_category_values: bool = False,
    client: Any | None = None,
) -> str:
    """Request an executive brief from Groq without sending raw records."""

    if not api_key.strip():
        raise ConfigurationError("A non-empty Groq API key is required.")
    if not model.strip():
        raise ConfigurationError("A non-empty Groq model name is required.")

    if client is None:
        try:
            from groq import Groq
        except ImportError as exc:
            raise ConfigurationError(
                'Groq support is not installed. Run: pip install -e ".[ai]"'
            ) from exc
        client = Groq(api_key=api_key)

    prompt = build_ai_prompt(summary, include_category_values=include_category_values)
    try:
        completion = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
        )
        content = completion.choices[0].message.content
    except Exception as exc:
        raise IntegrationError(
            f"Groq report generation failed ({type(exc).__name__}). No credential was logged."
        ) from exc

    if not isinstance(content, str) or not content.strip():
        raise IntegrationError("Groq returned an empty report.")
    return content.strip()


def deliver_to_slack(
    report_text: str,
    *,
    token: str,
    channel_id: str,
    report_path: Path,
    chart_path: Path | None = None,
    client: Any | None = None,
) -> None:
    """Deliver a report and optional chart without printing credentials."""

    if not token.startswith("xoxb-"):
        raise ConfigurationError("SLACK_BOT_TOKEN must be a Slack bot token.")
    if not channel_id.strip():
        raise ConfigurationError("SLACK_CHANNEL_ID must not be empty.")

    if client is None:
        try:
            from slack_sdk import WebClient
        except ImportError as exc:
            raise ConfigurationError(
                'Slack support is not installed. Run: pip install -e ".[slack]"'
            ) from exc
        client = WebClient(token=token)

    try:
        if len(report_text) <= SLACK_TEXT_LIMIT:
            message = report_text
        else:
            message = (
                "InsightDispatch completed the analysis. The full Markdown report is attached "
                "because it exceeds Slack's safe message length."
            )
        # Keep untrusted CSV values from becoming Slack mentions or mrkdwn controls.
        client.chat_postMessage(channel=channel_id, text=message, mrkdwn=False)

        if len(report_text) > SLACK_TEXT_LIMIT:
            client.files_upload_v2(
                channel=channel_id,
                file=str(report_path),
                title="InsightDispatch report",
            )
        if chart_path is not None and chart_path.is_file():
            client.files_upload_v2(
                channel=channel_id,
                file=str(chart_path),
                title="InsightDispatch chart",
            )
    except Exception as exc:
        code = _safe_slack_error_code(exc)
        detail = f" ({code})" if code else f" ({type(exc).__name__})"
        raise IntegrationError(f"Slack delivery failed{detail}. No credential was logged.") from exc


def _safe_slack_error_code(exception: Exception) -> str | None:
    response = getattr(exception, "response", None)
    if response is None or not hasattr(response, "get"):
        return None
    candidate = response.get("error")
    if isinstance(candidate, str) and re.fullmatch(r"[a-z0-9_]{1,80}", candidate):
        return candidate
    return None
