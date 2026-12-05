from dataclasses import dataclass

from githubkit_schemas.latest.models import Release, WebhooksRelease1


@dataclass(frozen=True, slots=True)
class PublishedRelease:
    repository: str
    repository_id: int
    release: Release | WebhooksRelease1
