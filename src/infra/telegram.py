import json
from pathlib import Path

from telebot import TeleBot
from telebot.types import InlineKeyboardMarkup, LinkPreviewOptions, MessageEntity

from src.models.telegram import TelegramMessage


def send_message(bot: TeleBot, message: TelegramMessage) -> int:
    options = LinkPreviewOptions(is_disabled=True)
    sent = bot.send_message(
        message.chat_id,
        message.text,
        entities=message.entities,
        reply_markup=message.keyboard,
        link_preview_options=options,
        message_effect_id=message.effect_id,
        timeout=2,
    )
    return sent.message_id


def write_message(path: Path, message: TelegramMessage) -> None:
    payload = {
        "chat_id": message.chat_id,
        "text": message.text,
        "entities": [entity.to_dict() for entity in message.entities],
        "reply_markup": message.keyboard.to_dict(),
        "message_effect_id": message.effect_id,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def read_message(path: Path) -> TelegramMessage:
    payload = json.loads(path.read_text(encoding="utf-8"))
    keyboard = InlineKeyboardMarkup.de_json(payload["reply_markup"])
    if keyboard is None:
        raise ValueError("Invalid Telegram keyboard")
    entities = [
        entity
        for item in payload["entities"]
        if (entity := MessageEntity.de_json(item)) is not None
    ]
    return TelegramMessage(
        payload["chat_id"],
        payload["text"],
        entities,
        keyboard,
        payload["message_effect_id"],
    )
