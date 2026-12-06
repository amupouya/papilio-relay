from dataclasses import replace

from telebot import TeleBot
from telebot.apihelper import ApiTelegramException

from src.infra.telegram import edit_message, send_message
from src.models.telegram import TelegramMessage
from src.services.telegram_payload import standard_message


def send_notification(bot: TeleBot, message: TelegramMessage) -> int:
    try:
        sent = send_message(bot, message)
    except ApiTelegramException as error:
        if error.error_code != 400 or not (
            message.banner
            or message.effect_id
            or any(entity.type == "custom_emoji" for entity in message.entities)
        ):
            raise
        plain = replace(standard_message(message), banner=None, rich_markdown=None)
        sent = send_message(bot, plain)
    return sent


def edit_notification(bot: TeleBot, message: TelegramMessage, message_id: int) -> int:
    try:
        return edit_message(bot, message, message_id)
    except ApiTelegramException as error:
        if error.error_code != 400:
            raise
        if error.description.startswith("Bad Request: message is not modified"):
            return message_id
        if not any(entity.type == "custom_emoji" for entity in message.entities):
            raise
        return edit_notification(bot, standard_message(message), message_id)
