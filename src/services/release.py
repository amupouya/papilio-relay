from urllib.parse import quote

from telebot.formatting import escape_markdown
from telebot.types import InlineKeyboardButton, InlineKeyboardMarkup

from src.models.delivery import DeliveryKey
from src.models.notification import Notification
from src.models.project import Project
from src.models.release import PublishedRelease
from src.models.telegram import TelegramTarget
from src.services.telegram_payload import telegram_message


def release_notice(
    event: PublishedRelease, project: Project, target: TelegramTarget
) -> Notification:
    release = event.release
    key = DeliveryKey("release", event.repository_id, release.id)
    name = project.name or event.repository.rsplit("/", 1)[-1]
    publisher = release.author.login if release.author is not None else None
    notes = release.body if isinstance(release.body, str) else None
    markdown = release_text(
        name, release.tag_name, publisher, notes, prerelease=release.prerelease
    )
    keyboard = _buttons(release.html_url, project, target)
    message = telegram_message(target, markdown, keyboard, more_label="Release notes")
    return Notification(key, message)


def release_text(
    project: str,
    version: str,
    publisher: str | None,
    notes: str | None,
    *,
    prerelease: bool,
) -> str:
    title = escape_markdown(f"{project} {version}")
    track = "🧪 Pre-release" if prerelease else "📦 Stable release"
    heading = f"🦋 **{title}**\n\n{track}"
    if publisher:
        author = escape_markdown(publisher)
        heading += f"\n\n🚀 Published by @{author}"
    return f"{heading}\n\n{notes.strip()}" if notes and notes.strip() else heading


def _buttons(
    url: str, project: Project, target: TelegramTarget
) -> InlineKeyboardMarkup:
    primary = "primary" if target.colored_buttons else None
    success = "success" if target.colored_buttons else None
    keyboard = InlineKeyboardMarkup()
    keyboard.row(
        InlineKeyboardButton(
            "Release notes",
            url=url,
            style=primary,
            icon_custom_emoji_id=target.emoji_id,
        )
    )
    resources = []
    if project.package:
        package = quote(project.package, safe="")
        resources.append(
            InlineKeyboardButton(
                "PyPI", url=f"https://pypi.org/project/{package}/", style=success
            )
        )
    if project.docs:
        resources.append(InlineKeyboardButton("Docs", url=project.docs))
    if resources:
        keyboard.row(*resources)
    return keyboard
