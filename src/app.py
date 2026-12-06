from pathlib import Path

from telebot import TeleBot

from src.infra.github import event_from_file, release_by_tag
from src.infra.telegram import read_message
from src.models.notification import Notification
from src.services.delivery import edit_notification, send_notification
from src.services.notifications import build_notification
from src.settings.config import Settings


def prepare_notification(
    settings: Settings,
    event_name: str | None,
    event_file: Path | None,
    release_tag: str | None,
) -> Notification | None:
    if release_tag:
        token = settings.github_token
        secret = token.get_secret_value() if token is not None else None
        event = release_by_tag(settings.repository, release_tag, secret)
    else:
        event = event_from_file(
            event_name or settings.event_name, event_file or settings.event_file
        )

    if event is None:
        return None
    return build_notification(settings, event)


def deliver_notification(
    settings: Settings, path: Path, *, message_id: int | None = None
) -> int:
    if settings.bot_token is None:
        raise ValueError("TELEGRAM_BOT_TOKEN is required for delivery")
    message = read_message(path)
    bot = TeleBot(settings.bot_token.get_secret_value(), threaded=False)
    if message_id is None:
        return send_notification(bot, message)
    return edit_notification(bot, message, message_id)
