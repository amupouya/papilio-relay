# Papilio Relay

Papilio Relay sends GitHub releases to a Telegram channel and newly opened pull requests to a maintainer’s private chat. Each notification runs as a GitHub Actions job and exits after delivery.

Release announcements show the version, publisher, and release notes, with buttons for GitHub, PyPI, and docs when configured. Notes that exceed Telegram's message limit continue on GitHub. Pull request alerts include the author and links to review the PR or open its changed files.

## Configure Telegram

Give the bot permission to post in the announcement channel. For private PR alerts, open a chat with the bot and send `/start`.

| GitHub setting | Value |
| --- | --- |
| Secret `TELEGRAM_BOT_TOKEN` | Bot token from BotFather. |
| Variable `TELEGRAM_CHANNEL` | Channel username such as `@your_channel` or its numeric ID. Required for releases. |
| Secret `TELEGRAM_OWNER_CHAT_ID` | Maintainer’s numeric chat ID. Leave it empty to skip PR alerts. |
| Variable `PAPILIO_PROJECTS` | Optional JSON map keyed by `owner/repo`. Each entry accepts `name`, `package`, `docs`, and `banner`. When set, the map limits which repositories the relay accepts. |

Each repository can supply its own cover URL in `PAPILIO_PROJECTS`.

```json
{
  "example/library": {"name": "Library", "banner": "https://example.com/library.png"},
  "example/worker": {"name": "Worker", "banner": "https://example.com/worker.png"}
}
```

## Announce releases from CI

Add this job under `jobs` in the tag workflow that creates your GitHub release. Replace `github-release` with that job’s ID and `YOUR-ORG/papilio-relay@PINNED_COMMIT_SHA` with the published relay action pinned to a trusted commit SHA. A release created with the workflow’s `GITHUB_TOKEN` normally cannot trigger another workflow, so use the same workflow for both jobs. [GitHub workflow triggers](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow)

```yaml
notify-release:
  needs: github-release
  runs-on: ubuntu-latest
  permissions:
    contents: read
  concurrency:
    group: papilio-release-${{ github.ref }}
  steps:
    - uses: YOUR-ORG/papilio-relay@PINNED_COMMIT_SHA
      with:
        release-tag: ${{ github.ref_name }}
        bot-token: ${{ secrets.TELEGRAM_BOT_TOKEN }}
        channel: ${{ vars.TELEGRAM_CHANNEL }}
        projects: ${{ vars.PAPILIO_PROJECTS }}
```

For releases published manually, you can invoke the same action from a `release` workflow with `types: [published]` and omit `release-tag`. Use one path per release. The relay skips drafts and releases from private repositories.

## Send private pull request alerts

Create a separate workflow on the base repository’s default branch. The workflow below reads the opening event, including for PRs from forks, using the pinned action. Keep this workflow dedicated to notifications and leave checkout and execution of PR code to a separate `pull_request` workflow. [GitHub’s guidance for pull request events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request_target)

```yaml
name: Notify maintainer
on:
  pull_request_target:
    types: [opened]
permissions: {}
jobs:
  notify:
    runs-on: ubuntu-latest
    steps:
      - uses: YOUR-ORG/papilio-relay@PINNED_COMMIT_SHA
        with:
          bot-token: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          owner-chat-id: ${{ secrets.TELEGRAM_OWNER_CHAT_ID }}
          projects: ${{ vars.PAPILIO_PROJECTS }}
```

### Telegram presentation

Standard emoji and colored buttons are enabled by default. Use `button-styles: 'false'` for standard buttons. Set `channel-emoji-id` or `owner-emoji-id` for eligible custom emoji and `owner-effect-id` for a private-chat message effect. The bot retries once with standard emoji when Telegram rejects the optional formatting with a bad-request response. [Telegram Bot API](https://core.telegram.org/bots/api#sendmessage)

Set `banner` to the project's public image URL. A release asset named `banner.png`, `banner.jpg`, `banner.jpeg`, or `banner.webp` overrides the project's default for that release. Use the same image proportions across projects to keep the channel consistent. The relay uses a photo caption for short notes and a rich message with the banner above the notes for longer releases. If Telegram rejects the banner, the relay retries with a standard text announcement. [Telegram Rich Messages](https://core.telegram.org/bots/api#rich-message-formatting-options)

### Reruns

For the tag workflow, the action reserves an empty GitHub Actions cache marker before sending. Reruns skip delivery while that marker remains available. GitHub can evict the marker. Check Telegram before rerunning a job whose send timed out. If you confirm delivery failed, delete the matching `papilio-relay-v1-release-…` entry in **Actions → Caches** before rerunning. Rerunning a PR or manual release workflow can send another notification. [GitHub cache scope and retention](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)

## Preview locally

From the relay checkout, use Python 3.11 or later to install the command and render the sample announcement.

```sh
python -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/papilio-relay --env-file .env.example prepare \
  --event release --event-file tests/fixtures/release.json
```

The preview prints `🦋 Papilio Tasks v4.2.0`, the release notes, and the publisher. Use `--output message.json` to write the prepared message with its buttons. The CLI loads environment variables by default and reads a dotenv file when you set `--env-file`.

To update an announcement in place, prepare its release again and pass its Telegram message ID and prepared file to `papilio-relay --env-file .env edit 123 message.json`. The send step logs the ID after delivery.

## Checks

```sh
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m pytest -q -W error
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/pyright --pythonpath .venv/bin/python
```

[MIT License](LICENSE)
