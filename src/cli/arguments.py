from argparse import ArgumentParser
from pathlib import Path

from src.cli.commands import edit, prepare, send


def build_parser() -> ArgumentParser:
    parser = ArgumentParser(prog="papilio-relay")
    parser.add_argument(
        "--env-file", type=Path, help="Load settings from a local env file"
    )
    commands = parser.add_subparsers(dest="command", required=True)

    prepare_parser = commands.add_parser(
        "prepare", help="Render a notification from a GitHub event"
    )
    prepare_parser.add_argument("--event")
    prepare_parser.add_argument("--event-file", type=Path)
    prepare_parser.add_argument("--release-tag")
    prepare_parser.add_argument("--output", type=Path)
    prepare_parser.set_defaults(run=prepare)

    send_parser = commands.add_parser("send", help="Send a prepared notification")
    send_parser.add_argument("message", type=Path)
    send_parser.set_defaults(run=send)

    edit_parser = commands.add_parser(
        "edit", help="Update an existing Telegram message"
    )
    edit_parser.add_argument("message_id", type=int)
    edit_parser.add_argument("message", type=Path)
    edit_parser.set_defaults(run=edit)
    return parser
