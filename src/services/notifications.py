from src.models.notification import GitHubNotification, Notification
from src.models.project import Project
from src.models.release import PublishedRelease
from src.models.telegram import TelegramTarget
from src.services.pull_requests import pull_request_notice
from src.services.release import release_notice
from src.settings.config import Settings


def build_notification(
    settings: Settings, event: GitHubNotification
) -> Notification | None:
    repository = (
        event.repository
        if isinstance(event, PublishedRelease)
        else event.repository.full_name
    )
    name = repository.casefold()
    if settings.repository and name != settings.repository.casefold():
        raise ValueError("The event does not belong to the workflow repository")

    project = settings.projects.get(name)
    if project is None:
        if settings.projects:
            raise ValueError(
                "The event repository is not configured in PAPILIO_PROJECTS"
            )
        project = Project()

    if isinstance(event, PublishedRelease):
        if settings.channel is None:
            raise ValueError("TELEGRAM_CHANNEL is required for release announcements")
        target = TelegramTarget(
            settings.channel, settings.colored_buttons, settings.channel_emoji
        )
        return release_notice(event, project, target)
    if settings.owner_chat_id is None:
        return None
    target = TelegramTarget(
        settings.owner_chat_id,
        settings.colored_buttons,
        settings.owner_emoji,
        settings.owner_effect,
    )
    return pull_request_notice(event, project, target)
