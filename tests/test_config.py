from pathlib import Path

import pytest

from insightdispatch.config import DEFAULT_GROQ_MODEL, RuntimeSettings
from insightdispatch.errors import ConfigurationError


def test_loads_settings_from_explicit_environment_without_exposing_secrets() -> None:
    settings = RuntimeSettings.load(
        environ={
            "GROQ_API_KEY": "gsk-super-secret",
            "GROQ_MODEL": "test-model",
            "SLACK_BOT_TOKEN": "xoxb-super-secret",
            "SLACK_CHANNEL_ID": "C123",
        }
    )

    assert settings.groq_model == "test-model"
    assert settings.slack_channel_id == "C123"
    assert "super-secret" not in repr(settings)
    settings.validate_for(use_ai=True, deliver_to_slack=True)


def test_blank_values_are_treated_as_missing() -> None:
    settings = RuntimeSettings.load(
        environ={"GROQ_API_KEY": " ", "SLACK_BOT_TOKEN": "", "SLACK_CHANNEL_ID": " "}
    )

    with pytest.raises(ConfigurationError, match="GROQ_API_KEY"):
        settings.validate_for(use_ai=True, deliver_to_slack=False)


def test_local_run_needs_no_credentials() -> None:
    settings = RuntimeSettings.load(environ={})

    assert settings.groq_model == DEFAULT_GROQ_MODEL
    settings.validate_for(use_ai=False, deliver_to_slack=False)


def test_explicit_missing_env_file_is_actionable(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="Environment file not found"):
        RuntimeSettings.load(dotenv_path=tmp_path / "missing.env")


def test_model_override_wins_over_environment() -> None:
    settings = RuntimeSettings.load(
        environ={"GROQ_MODEL": "environment-model"},
        model_override="command-model",
    )

    assert settings.groq_model == "command-model"
