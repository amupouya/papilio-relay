import re
from datetime import UTC
from textwrap import shorten

from githubkit_schemas.latest.models import PullRequestWebhook, WebhookPullRequestOpened
from telebot.types import InlineKeyboardButton, InlineKeyboardMarkup, MessageEntity
from telegramify_markdown.entity import utf16_len

from src.models.delivery import DeliveryKey
from src.models.notification import Notification
from src.models.project import Project
from src.models.telegram import TelegramTarget
from src.services.telegram_payload import formatted_message

_TEMPLATE_COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.DOTALL)


def pull_request_notice(
    event: WebhookPullRequestOpened, project: Project, target: TelegramTarget
) -> Notification:
    pr = event.pull_request
    key = DeliveryKey("pull_request", event.repository.id, event.number)
    name = project.name or event.repository.name
    primary = "primary" if target.colored_buttons else None
    success = "success" if target.colored_buttons else None
    keyboard = InlineKeyboardMarkup()
    keyboard.row(
        InlineKeyboardButton(
            "Review PR",
            url=pr.html_url,
            style=primary,
            icon_custom_emoji_id=target.emoji_id,
        ),
        InlineKeyboardButton(
            "Files changed", url=f"{pr.html_url}/files", style=success
        ),
        InlineKeyboardButton("Commits", url=f"{pr.html_url}/commits"),
    )
    text, entities = _pull_request_text(name, pr)
    message = formatted_message(target, text, entities, keyboard)
    return Notification(key, message)


def _pull_request_text(
    project: str, pr: PullRequestWebhook
) -> tuple[str, list[MessageEntity]]:
    label = "Draft pull request" if pr.draft else "New pull request"
    name = shorten(project, width=100, placeholder="…")
    heading = f"{label} · {name} #{pr.number}"
    title = shorten(pr.title, width=256, placeholder="…") or "Untitled pull request"
    prefix = f"🔗 {heading}\n\n"
    text = prefix + title + "\n\n" + "\n".join(_pull_request_details(pr))
    entities = [
        MessageEntity("bold", utf16_len("🔗 "), utf16_len(heading)),
        MessageEntity("bold", utf16_len(prefix), utf16_len(title)),
    ]

    description = shorten(
        _TEMPLATE_COMMENT.sub("", pr.body or ""), width=700, placeholder="…"
    )
    if description:
        text += "\n\n📝 Description\n"
        entities.append(
            MessageEntity("blockquote", utf16_len(text), utf16_len(description))
        )
        text += description
    return text, entities


def _pull_request_details(pr: PullRequestWebhook) -> list[str]:
    opened = pr.created_at.astimezone(UTC).strftime("%d %b %Y · %H:%M UTC")
    head = pr.head.ref
    if pr.head.repo:
        head_owner = pr.head.repo.full_name.split("/", 1)[0]
        head = f"{head_owner}:{head}"
    role = (
        pr.author_association.lower()
        .replace("_", " ")
        .replace("first time", "first-time")
    )
    author = f"👤 Opened by @{pr.user.login}"
    if role != "none":
        author += f" · {role}"
    details = [
        f"📦 {pr.base.repo.full_name}",
        author,
        f"🌿 {head} → {pr.base.ref}",
        f"📊 Files {pr.changed_files:,} · Commits {pr.commits:,} · "
        f"+{pr.additions:,} / −{pr.deletions:,}",
        f"🕒 {opened}",
    ]
    reviewers = [f"@{user.login}" for user in pr.requested_reviewers or []]
    base_owner = pr.base.repo.full_name.split("/", 1)[0]
    reviewers.extend(f"@{base_owner}/{team.slug}" for team in pr.requested_teams or [])
    for label, values in (
        ("🏷 Labels", [item.name for item in pr.labels]),
        ("👀 Requested review", reviewers),
        ("👥 Assigned to", [f"@{user.login}" for user in pr.assignees or []]),
    ):
        if values:
            names = ", ".join(values[:5])
            if len(values) > 5:
                names += f" +{len(values) - 5} more"
            details.append(f"{label} · {names}")
    if pr.milestone:
        details.append(f"🎯 Milestone · {pr.milestone.title}")
    return details
