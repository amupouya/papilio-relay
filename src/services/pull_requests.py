from githubkit_schemas.latest.models import WebhookPullRequestOpened
from telebot.formatting import escape_markdown
from telebot.types import InlineKeyboardButton, InlineKeyboardMarkup

from src.models.delivery import DeliveryKey
from src.models.notification import Notification
from src.models.project import Project
from src.models.telegram import TelegramTarget
from src.services.telegram_payload import telegram_message


def pull_request_notice(
    event: WebhookPullRequestOpened, project: Project, target: TelegramTarget
) -> Notification:
    pr = event.pull_request
    key = DeliveryKey("pull_request", event.repository.id, event.number)
    name = project.name or event.repository.name
    markdown = _pull_request_text(name, event)
    primary = "primary" if target.colored_buttons else None
    keyboard = InlineKeyboardMarkup()
    keyboard.row(
        InlineKeyboardButton(
            "Review PR",
            url=pr.html_url,
            style=primary,
            icon_custom_emoji_id=target.emoji_id,
        ),
        InlineKeyboardButton("Files changed", url=f"{pr.html_url}/files"),
    )
    message = telegram_message(target, markdown, keyboard, more_label="Review PR")
    return Notification(key, message)


def _pull_request_text(project: str, event: WebhookPullRequestOpened) -> str:
    pr = event.pull_request
    label = "Draft pull request" if pr.draft else "New pull request"
    heading = escape_markdown(f"{label} · {project} #{event.number}")
    title = escape_markdown(pr.title)
    author = escape_markdown(pr.user.login)
    head = escape_markdown(pr.head.ref)
    base = escape_markdown(pr.base.ref)
    return (
        f"🔀 **{heading}**\n\n{title}\n\n👤 Opened by @{author}\n\n🌿 {head} → {base}"
    )
