import pytest


@pytest.fixture
def cli_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TELEGRAM_CHANNEL", "@example_channel")
    monkeypatch.setenv("TELEGRAM_BUTTON_STYLES", "true")
    monkeypatch.setenv(
        "PAPILIO_PROJECTS",
        '{"example/papilio-tasks":{"name":"Papilio Tasks","package":"papilio-tasks"}}',
    )
    for name in (
        "GITHUB_REPOSITORY",
        "GITHUB_OUTPUT",
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_OWNER_CHAT_ID",
        "TELEGRAM_CHANNEL_CUSTOM_EMOJI_ID",
        "TELEGRAM_OWNER_CUSTOM_EMOJI_ID",
        "TELEGRAM_OWNER_MESSAGE_EFFECT_ID",
    ):
        monkeypatch.delenv(name, raising=False)
