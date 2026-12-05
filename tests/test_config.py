from pathlib import Path

import pytest

from src.models.project import Project
from src.settings.config import load_settings


def test_aliases_read_dotenv_and_respect_environment_overrides(
    cli_environment: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("PAPILIO_PROJECTS")
    monkeypatch.setenv("TELEGRAM_CHANNEL", "@configured_channel")
    env_file = tmp_path / ".env"
    env_file.write_text(
        "TELEGRAM_BOT_TOKEN=123456:example-token\n"
        "TELEGRAM_CHANNEL=@default_channel\n"
        'PAPILIO_PROJECTS=\'{"EXAMPLE/tasks":{"name":"Example Tasks"}}\'\n'
        "TELEGRAM_OWNER_CHAT_ID=\n",
        encoding="utf-8",
    )

    settings = load_settings(env_file)

    assert settings.channel == "@configured_channel"
    assert settings.projects == {"example/tasks": Project(name="Example Tasks")}
    assert settings.owner_chat_id is None
    assert settings.bot_token is not None
    assert "example-token" not in repr(settings)
