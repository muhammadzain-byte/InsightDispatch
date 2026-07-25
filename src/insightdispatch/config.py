"""Runtime configuration loaded without exposing credential values."""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

from insightdispatch.errors import ConfigurationError

DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"


@dataclass(frozen=True, slots=True)
class RuntimeSettings:
    """Configuration for optional Groq and Slack integrations."""

    groq_api_key: str | None = field(default=None, repr=False)
    groq_model: str = DEFAULT_GROQ_MODEL
    slack_bot_token: str | None = field(default=None, repr=False)
    slack_channel_id: str | None = None

    @classmethod
    def load(
        cls,
        *,
        dotenv_path: Path | None = None,
        environ: Mapping[str, str] | None = None,
        model_override: str | None = None,
    ) -> "RuntimeSettings":
        """Load settings from a dotenv file and the process environment.

        An explicit ``environ`` mapping is useful for tests and intentionally
        bypasses dotenv loading.
        """

        if environ is None:
            selected_path = dotenv_path or Path.cwd() / ".env"
            if dotenv_path is not None and not selected_path.is_file():
                raise ConfigurationError(f"Environment file not found: {selected_path}")
            if selected_path.is_file():
                load_dotenv(dotenv_path=selected_path, override=False)
            environ = os.environ

        def optional(name: str) -> str | None:
            value = environ.get(name, "").strip()
            return value or None

        return cls(
            groq_api_key=optional("GROQ_API_KEY"),
            groq_model=model_override or optional("GROQ_MODEL") or DEFAULT_GROQ_MODEL,
            slack_bot_token=optional("SLACK_BOT_TOKEN"),
            slack_channel_id=optional("SLACK_CHANNEL_ID"),
        )

    def validate_for(self, *, use_ai: bool, deliver_to_slack: bool) -> None:
        """Validate only the integrations explicitly requested by the user."""

        if use_ai and not self.groq_api_key:
            raise ConfigurationError(
                "GROQ_API_KEY is required with --ai. Add it to .env or the environment."
            )
        if deliver_to_slack:
            if not self.slack_bot_token:
                raise ConfigurationError(
                    "SLACK_BOT_TOKEN is required with --slack. Add it to .env or the environment."
                )
            if not self.slack_channel_id:
                raise ConfigurationError(
                    "SLACK_CHANNEL_ID is required with --slack. Add it to .env or the environment."
                )
