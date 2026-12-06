import json
import sys
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock

import pytest
from requests import Response
from requests.exceptions import ReadTimeout
from telebot import apihelper
from telebot.types import InlineKeyboardMarkup

from src.cli.main import main
from src.infra.telegram import write_message
from src.models.telegram import TelegramTarget
from src.services.telegram_payload import telegram_message

_FIXTURES = Path(__file__).parent / "fixtures"


def telegram_reply(status: int, payload: dict[str, object]) -> Response:
    response = Response()
    response.status_code = status
    response.raw = BytesIO(json.dumps(payload).encode())
    response.headers["Content-Type"] = "application/json"
    return response


def sent_message() -> Response:
    message = {
        "message_id": 81,
        "date": 1796472000,
        "chat": {"id": 42, "type": "private"},
    }
    return telegram_reply(200, {"ok": True, "result": message})


@pytest.fixture
def prepared_pull_request(
    cli_environment: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    monkeypatch.setenv("TELEGRAM_OWNER_CHAT_ID", "42")
    monkeypatch.setenv("TELEGRAM_OWNER_CUSTOM_EMOJI_ID", "123")
    monkeypatch.setenv("TELEGRAM_OWNER_MESSAGE_EFFECT_ID", "456")
    event = _FIXTURES / "pull_request.json"
    path = tmp_path / "message.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "papilio-relay",
            "prepare",
            "--event",
            "pull_request_target",
            "--event-file",
            str(event),
            "--output",
            str(path),
        ],
    )
    main()
    monkeypatch.setattr(sys, "argv", ["papilio-relay", "send", str(path)])
    return path


def test_send_requires_a_token(
    prepared_pull_request: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as error:
        main()

    assert error.value.code == 2
    assert "TELEGRAM_BOT_TOKEN is required" in capsys.readouterr().err


def test_send_falls_back_when_telegram_rejects_premium_formatting(
    prepared_pull_request: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:test_token")
    rejected = telegram_reply(
        400, {"ok": False, "error_code": 400, "description": "Unsupported custom emoji"}
    )
    http = Mock(side_effect=[rejected, sent_message()])
    monkeypatch.setattr(apihelper, "CUSTOM_REQUEST_SENDER", http)

    main()

    assert capsys.readouterr().out == "Telegram message sent (81)\n"
    assert all(call.args[1].endswith("/sendMessage") for call in http.call_args_list)
    rich, plain = [call.kwargs["params"] for call in http.call_args_list]
    assert rich["chat_id"] == "42"
    assert rich["message_effect_id"] == "456"
    assert json.loads(rich["entities"])[0] == {
        "type": "custom_emoji",
        "offset": 0,
        "length": 2,
        "custom_emoji_id": "123",
    }
    assert "message_effect_id" not in plain
    assert plain["text"].startswith("🔗")
    assert all(
        entity["type"] != "custom_emoji" for entity in json.loads(plain["entities"])
    )
    button = json.loads(plain["reply_markup"])["inline_keyboard"][0][0]
    assert "icon_custom_emoji_id" not in button
    assert button["text"] == "Review PR"


def test_read_timeout_fails_without_resending_or_exposing_the_token(
    prepared_pull_request: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    token = "123456:test_token"
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", token)
    http = Mock(side_effect=ReadTimeout(f"timed out calling /bot{token}/sendMessage"))
    monkeypatch.setattr(apihelper, "CUSTOM_REQUEST_SENDER", http)

    with pytest.raises(SystemExit) as error:
        main()

    assert error.value.code == 2
    message = capsys.readouterr().err
    assert "ReadTimeout" in message
    assert token not in message
    http.assert_called_once()


def test_edit_uses_existing_message_id_and_preserves_formatting(
    prepared_pull_request: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:test_token")
    monkeypatch.setattr(
        sys, "argv", ["papilio-relay", "edit", "81", str(prepared_pull_request)]
    )
    http = Mock(return_value=sent_message())
    monkeypatch.setattr(apihelper, "CUSTOM_REQUEST_SENDER", http)

    main()

    assert capsys.readouterr().out == "Telegram message edited (81)\n"
    http.assert_called_once()
    assert http.call_args.args[1].endswith("/editMessageText")
    payload = http.call_args.kwargs["params"]
    prepared = json.loads(prepared_pull_request.read_text())
    assert payload["message_id"] == 81
    assert payload["text"] == prepared["text"]
    assert json.loads(payload["entities"]) == prepared["entities"]
    assert json.loads(payload["reply_markup"]) == prepared["reply_markup"]
    assert "message_effect_id" not in payload


@pytest.mark.parametrize(
    ("body", "method"),
    [
        ("Short announcement.\n\n```bash\npip install package\n```", "sendPhoto"),
        (
            "Long announcement. " * 80 + "\n\n```bash\npip install package\n```",
            "sendRichMessage",
        ),
    ],
)
def test_send_banner_keeps_code_blocks_and_falls_back_to_text_on_rejection(
    cli_environment: None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    body: str,
    method: str,
) -> None:
    banner = "https://example.com/cover.png"
    message = telegram_message(
        TelegramTarget("@example_channel"),
        body,
        InlineKeyboardMarkup(),
        banner=banner,
    )
    path = tmp_path / "message.json"
    write_message(path, message)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:test_token")
    monkeypatch.setattr(sys, "argv", ["papilio-relay", "send", str(path)])
    rejected = telegram_reply(
        400, {"ok": False, "error_code": 400, "description": "Failed to get HTTP URL"}
    )
    http = Mock(side_effect=[rejected, sent_message()])
    monkeypatch.setattr(apihelper, "CUSTOM_REQUEST_SENDER", http)

    main()

    with_banner, fallback = http.call_args_list
    assert with_banner.args[1].endswith(f"/{method}")
    params = with_banner.kwargs["params"]
    if method == "sendPhoto":
        assert params["photo"] == banner
        assert json.loads(params["caption_entities"])[0]["type"] == "pre"
    else:
        rich = json.loads(params["rich_message"])
        assert rich["media"][0]["media"]["media"] == banner
        assert rich["markdown"].endswith(body)
    assert fallback.args[1].endswith("/sendMessage")
    assert fallback.kwargs["params"]["text"] == message.text
