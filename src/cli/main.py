from argparse import Namespace
from collections.abc import Callable

from githubkit.exception import GitHubException
from pydantic import ValidationError
from pydantic_settings import SettingsError
from requests.exceptions import RequestException
from telebot.apihelper import ApiException

from src.cli.arguments import build_parser
from src.settings.config import Settings, load_settings


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    run: Callable[[Settings, Namespace], None] = args.run
    try:
        settings = load_settings(args.env_file)
        run(settings, args)
    except (ApiException, GitHubException, RequestException) as error:
        parser.error(f"Notification failed ({type(error).__name__})")
    except (SettingsError, ValidationError, ValueError, OSError) as error:
        parser.error(str(error))
