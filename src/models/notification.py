from dataclasses import dataclass

from githubkit_schemas.latest.models import WebhookPullRequestOpened

from src.models.delivery import DeliveryKey
from src.models.release import PublishedRelease
from src.models.telegram import TelegramMessage

GitHubNotification = PublishedRelease | WebhookPullRequestOpened


@dataclass(frozen=True, slots=True)
class Notification:
    key: DeliveryKey
    message: TelegramMessage
