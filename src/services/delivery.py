from telebot import TeleBot
from telebot.apihelper import ApiTelegramException

from src.infra.telegram import send_message
from src.models.telegram import TelegramMessage
from src.services.telegram_payload import standard_message


def send_notification(bot: TeleBot, message: TelegramMessage) -> int:
    try:
        sent = send_message(bot, message)
    except ApiTelegramException as error:
        if error.error_code != 400 or not (
            message.effect_id
            or any(entity.type == "custom_emoji" for entity in message.entities)
        ):
            raise
        plain = standard_message(message)
        sent = send_message(bot, plain)
    return sent
