from pathlib import Path

from githubkit import GitHub
from githubkit.webhooks import parse
from githubkit_schemas.latest.models import (
    WebhookPullRequestOpened,
    WebhookReleasePublished,
)

from src.models.notification import GitHubNotification
from src.models.release import PublishedRelease


def event_from_file(kind: str | None, path: Path | None) -> GitHubNotification | None:
    if not kind or path is None:
        raise ValueError("Provide a GitHub event name and event file")
    if kind == "pull_request_target":
        kind = "pull_request"
    if kind not in {"release", "pull_request"}:
        return None
    event = parse(kind, path.read_bytes())
    if isinstance(event, WebhookPullRequestOpened):
        return event
    if isinstance(event, WebhookReleasePublished) and not (
        event.repository.private or event.release.draft
    ):
        return PublishedRelease(
            event.repository.full_name, event.repository.id, event.release
        )
    return None


def release_by_tag(
    repository: str | None, tag: str, token: str | None
) -> PublishedRelease | None:
    if not repository or not token:
        raise ValueError(
            "Looking up a release requires GITHUB_REPOSITORY and GITHUB_TOKEN"
        )
    owner, _, name = repository.partition("/")
    if not owner or not name or "/" in name:
        raise ValueError("GITHUB_REPOSITORY must use the owner/repository format")
    with GitHub(token) as github:
        repo = github.rest.repos.get(owner, name).parsed_data
        if repo.private:
            return None
        release = github.rest.repos.get_release_by_tag(owner, name, tag).parsed_data
    return None if release.draft else PublishedRelease(repo.full_name, repo.id, release)
