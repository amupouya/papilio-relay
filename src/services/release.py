from string import punctuation
from urllib.parse import quote

from telebot.types import InlineKeyboardButton, InlineKeyboardMarkup

from src.models.delivery import DeliveryKey
from src.models.notification import Notification
from src.models.project import Project
from src.models.release import PublishedRelease
from src.models.telegram import TelegramTarget
from src.services.telegram_payload import telegram_message

_MARKDOWN_ESCAPES = str.maketrans({char: f"\\{char}" for char in punctuation})
_BANNER_ASSETS = {"banner.jpg", "banner.jpeg", "banner.png", "banner.webp"}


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
    banner = next(
        (
            asset.browser_download_url
            for asset in release.assets
            if asset is not None and asset.name.casefold() in _BANNER_ASSETS
        ),
        project.banner,
    )
    message = telegram_message(target, markdown, keyboard, banner=banner)
    return Notification(key, message)


def release_text(
    project: str,
    version: str,
    publisher: str | None,
    notes: str | None,
    *,
    prerelease: bool,
) -> str:
    title = " ".join(f"{project} {version}".split()).translate(_MARKDOWN_ESCAPES)
    track = "Pre-release" if prerelease else "Stable release"
    heading = f"**🦋 {title}**  \n*{track}*"
    if publisher == "github-actions[bot]":
        heading += " · [GitHub Actions](https://github.com/apps/github-actions)"
    elif publisher:
        author = f"@{publisher.removesuffix('[bot]')}".translate(_MARKDOWN_ESCAPES)
        profile = f"https://github.com/{quote(publisher, safe='')}"
        heading += f" · [{author}]({profile})"
    # Keep indentation on the first line of the notes, including indented code.
    body = notes.strip("\r\n") if notes else ""
    return f"{heading}\n\n{body}" if body.strip() else heading


def _buttons(
    url: str, project: Project, target: TelegramTarget
) -> InlineKeyboardMarkup:
    primary = "primary" if target.colored_buttons else None
    keyboard = InlineKeyboardMarkup()
    buttons = [
        InlineKeyboardButton(
            "GitHub",
            url=url,
            style=primary,
            icon_custom_emoji_id=target.emoji_id,
        )
    ]
    if project.package:
        package = quote(project.package, safe="")
        buttons.append(
            InlineKeyboardButton("PyPI", url=f"https://pypi.org/project/{package}/")
        )
    if project.docs:
        buttons.append(InlineKeyboardButton("Docs", url=project.docs))
    keyboard.row(*buttons)
    return keyboard
