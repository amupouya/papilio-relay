from argparse import Namespace

from src.app import deliver_notification, prepare_notification
from src.infra.telegram import write_message
from src.settings.config import Settings


def prepare(settings: Settings, args: Namespace) -> None:
    notice = prepare_notification(
        settings, args.event, args.event_file, args.release_tag
    )
    if notice is None:
        return
    if args.output is None:
        print(notice.message.text)
        return

    write_message(args.output, notice.message)
    if settings.github_output is not None:
        key = notice.key
        receipt = f"papilio-relay-v1-{key.kind}-{key.repository_id}-{key.event_id}"
        with settings.github_output.open("a", encoding="utf-8") as file:
            file.write(f"receipt-key={receipt}\n")


def send(settings: Settings, args: Namespace) -> None:
    message_id = deliver_notification(settings, args.message)
    print(f"Telegram message sent ({message_id})")


def edit(settings: Settings, args: Namespace) -> None:
    if args.message_id <= 0:
        raise ValueError("A Telegram message ID must be positive")
    message_id = deliver_notification(
        settings, args.message, message_id=args.message_id
    )
    print(f"Telegram message edited ({message_id})")
