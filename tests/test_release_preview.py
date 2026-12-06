import json
import sys
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest
from githubkit_schemas.latest.models import Release, ReleaseAsset
from telebot.types import InlineKeyboardMarkup

from src.cli.main import main
from src.infra.github import event_from_file
from src.models.project import Project
from src.models.release import PublishedRelease
from src.models.telegram import TelegramTarget
from src.services.notifications import build_notification
from src.services.release import release_notice, release_text
from src.services.telegram_payload import telegram_message
from src.settings.config import load_settings

_FIXTURES = Path(__file__).parent / "fixtures"
_RELEASE = _FIXTURES / "release.json"


def test_release_renders_wrapped_notes_and_keeps_code_entities() -> None:
    markdown = release_text(
        "Papilio [DB]",
        "v6.0.0",
        "github-actions[bot]",
        "### Install\n\n"
        "- **Use `papilio_db` with 🦋\n  the integration extra.**\n\n"
        "~~~python\n  print('🦋')\n~~~",
        prerelease=False,
    )
    message = telegram_message(
        TelegramTarget("@example_channel"), markdown, InlineKeyboardMarkup()
    )
    assert message.text.startswith(
        "🦋 Papilio [DB] v6.0.0\nStable release · GitHub Actions\n\nInstall"
    )
    assert "• Use papilio_db with 🦋 the integration extra." in message.text

    encoded = message.text.encode("utf-16-le")
    snippets = [entity for entity in message.entities if entity.type in {"code", "pre"}]
    assert [
        (
            entity.type,
            entity.language,
            encoded[2 * entity.offset : 2 * (entity.offset + entity.length)].decode(
                "utf-16-le"
            ),
        )
        for entity in snippets
    ] == [("code", None, "papilio_db"), ("pre", "python", "  print('🦋')")]
    for snippet in snippets:
        assert all(
            entity is snippet
            or entity.offset >= snippet.offset + snippet.length
            or entity.offset + entity.length <= snippet.offset
            for entity in message.entities
        )


def test_release_excerpt_leaves_an_oversized_code_block_on_github() -> None:
    markdown = "🦋 **Release**\n\nInstall\n\n```bash\n" + "echo 🦋\n" * 800 + "```"
    message = telegram_message(
        TelegramTarget("@example_channel"), markdown, InlineKeyboardMarkup()
    )
    assert message.text == (
        "🦋 Release\n\nInstall\n\n… Read the full release notes on GitHub."
    )
    assert [entity.type for entity in message.entities] == ["bold"]


def test_release_keeps_full_notes_when_they_fit_in_telegram() -> None:
    intro = "This release introduces the standalone `papilio-db` package."
    markdown = release_text(
        "Papilio DB",
        "v6.0.0",
        "github-actions[bot]",
        "### Papilio DB launch\n\n"
        + intro
        + "\n\n"
        + "- A detailed entry with implementation notes.\n" * 20,
        prerelease=False,
    )
    message = telegram_message(
        TelegramTarget("@example_channel"), markdown, InlineKeyboardMarkup()
    )
    assert intro.replace("`", "") in message.text
    assert "Papilio DB launch" in message.text
    assert message.text.count("• A detailed entry with implementation notes.") == 20
    assert "… Read the full release notes on GitHub." not in message.text
    assert [entity.type for entity in message.entities].count("code") == 1


def test_release_writes_prepared_message_and_receipt(
    cli_environment: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "message.json"
    github_output = tmp_path / "github-output"
    monkeypatch.setenv("GITHUB_EVENT_NAME", "release")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(_RELEASE))
    monkeypatch.setenv("GITHUB_REPOSITORY", "Example/papilio-tasks")
    monkeypatch.setenv("GITHUB_OUTPUT", str(github_output))
    monkeypatch.setattr(
        sys, "argv", ["papilio-relay", "prepare", "--output", str(output)]
    )

    main()

    preview = json.loads(output.read_text())
    assert preview["chat_id"] == "@example_channel"
    assert "Papilio Tasks v4.2.0" in preview["text"]
    assert "Add reusable queue settings." in preview["text"]
    assert "@example-contributor" in preview["text"]
    assert {entity["type"] for entity in preview["entities"]} >= {"bold"}
    buttons = preview["reply_markup"]["inline_keyboard"]
    ((github, pypi),) = buttons
    assert pypi["text"] == "PyPI"
    assert pypi["url"] == "https://pypi.org/project/papilio-tasks/"
    assert github["text"] == "GitHub"
    assert github["url"].endswith("/releases/tag/v4.2.0")
    assert github["style"] == "primary"
    assert all("icon_custom_emoji_id" not in button for button in buttons[0])
    event = json.loads(_RELEASE.read_text())
    repo_id, release_id = event["repository"]["id"], event["release"]["id"]
    assert (
        github_output.read_text()
        == f"receipt-key=papilio-relay-v1-release-{repo_id}-{release_id}\n"
    )


def test_release_banner_prefers_the_release_asset_over_the_project_default() -> None:
    payload = json.loads(_RELEASE.read_text())
    release = Release.model_validate(payload["release"])
    banner = ReleaseAsset(
        url="https://api.github.com/repos/example/papilio-tasks/releases/assets/5",
        id=5,
        node_id="asset",
        name="banner.png",
        browser_download_url="https://example.com/version-banner.png",
        label=None,
        state="uploaded",
        content_type="image/png",
        size=128,
        digest=None,
        download_count=0,
        created_at=release.created_at,
        updated_at=release.created_at,
        uploader=None,
    )
    repository = payload["repository"]
    event = PublishedRelease(repository["full_name"], repository["id"], release)
    project = Project(banner="https://example.com/project-banner.png")
    target = TelegramTarget("@example_channel")
    assert release_notice(event, project, target).message.banner == project.banner

    release = release.model_copy(update={"assets": [banner]})
    event = PublishedRelease(event.repository, event.repository_id, release)
    assert (
        release_notice(event, project, target).message.banner
        == banner.browser_download_url
    )


def test_release_uses_only_the_banner_configured_for_its_repository(
    cli_environment: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    event = event_from_file("release", _RELEASE)
    assert isinstance(event, PublishedRelease)
    banners = {
        "example/library": "https://example.com/library.png",
        "example/worker": "https://example.com/worker.png",
        "example/tools": None,
    }
    monkeypatch.setenv(
        "PAPILIO_PROJECTS",
        json.dumps(
            {repository: {"banner": banner} for repository, banner in banners.items()}
        ),
    )
    settings = load_settings(None)

    for repository, banner in banners.items():
        notice = build_notification(settings, replace(event, repository=repository))
        assert notice is not None
        assert notice.message.banner == banner


def test_release_by_tag_can_preview_without_a_release_event(
    cli_environment: None,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    event = event_from_file("release", _RELEASE)
    assert isinstance(event, PublishedRelease)
    monkeypatch.setenv("GITHUB_REPOSITORY", event.repository)
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    monkeypatch.setattr(
        sys, "argv", ["papilio-relay", "prepare", "--release-tag", "v4.2.0"]
    )

    payload = json.loads(_RELEASE.read_text())["release"]
    del payload["body"]
    release = Release.model_validate(payload)

    with patch("src.infra.github.GitHub") as github:
        repos = github.return_value.__enter__.return_value.rest.repos
        repo = repos.get.return_value.parsed_data
        repo.private = False
        repo.full_name = event.repository
        repo.id = event.repository_id
        repos.get_release_by_tag.return_value.parsed_data = release

        main()

        repos.get_release_by_tag.assert_called_once_with(
            "Example", "papilio-tasks", "v4.2.0"
        )

    assert "Papilio Tasks v4.2.0" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("private", "repository"),
    [(True, "Example/papilio-tasks"), (False, "Other/papilio-tasks")],
)
def test_release_requires_a_configured_public_repository(
    cli_environment: None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    private: bool,
    repository: str,
) -> None:
    payload = json.loads(_RELEASE.read_text())
    payload["repository"].update(private=private, full_name=repository)
    event = tmp_path / "release.json"
    event.write_text(json.dumps(payload))
    output = tmp_path / "message.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "papilio-relay",
            "prepare",
            "--event",
            "release",
            "--event-file",
            str(event),
            "--output",
            str(output),
        ],
    )

    if private:
        main()
    else:
        with pytest.raises(SystemExit) as error:
            main()
        assert error.value.code == 2
        assert "not configured in PAPILIO_PROJECTS" in capsys.readouterr().err
    assert not output.exists()


@pytest.mark.parametrize("owner", [None, "42"])
def test_opened_pull_request_is_only_prepared_for_the_owner(
    cli_environment: None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    owner: str | None,
) -> None:
    path = _FIXTURES / "pull_request.json"
    output = tmp_path / "message.json"
    github_output = tmp_path / "github-output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(github_output))
    if owner is not None:
        monkeypatch.setenv("TELEGRAM_OWNER_CHAT_ID", owner)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "papilio-relay",
            "prepare",
            "--event",
            "pull_request_target",
            "--event-file",
            str(path),
            "--output",
            str(output),
        ],
    )

    main()

    if owner is None:
        assert not output.exists()
        assert not github_output.exists()
    else:
        message = json.loads(output.read_text())
        assert message["chat_id"] == int(owner)
        assert "📦 Example/papilio-tasks" in message["text"]
        assert "👤 Opened by @example-contributor · owner" in message["text"]
        assert "🌿 Example:docs/latency → main" in message["text"]
        assert "📊 Files 1 · Commits 1 · +1 / −1" in message["text"]
        assert "🕒 15 May 2019 · 15:20 UTC" in message["text"]
        assert "👀 Requested review · @octocat" in message["text"]
        assert "👥 Assigned to · @Example" in message["text"]
        text = message["text"].encode("utf-16-le")
        (quote,) = (
            text[
                2 * entity["offset"] : 2 * (entity["offset"] + entity["length"])
            ].decode("utf-16-le")
            for entity in message["entities"]
            if entity["type"] == "blockquote"
        )
        assert (
            quote == "This is a pretty simple change that we need to pull into master."
        )
        review, files, commits = message["reply_markup"]["inline_keyboard"][0]
        assert review["text"] == "Review PR"
        assert files["url"].endswith("/files")
        assert commits["url"].endswith("/commits")
        assert github_output.read_text().startswith(
            "receipt-key=papilio-relay-v1-pull_request-"
        )
