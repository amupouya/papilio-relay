from dataclasses import replace

from telebot.types import InlineKeyboardButton, InlineKeyboardMarkup, MessageEntity
from telegramify_markdown import convert, split_entities
from telegramify_markdown.config import RenderConfig
from telegramify_markdown.entity import utf16_len

from src.models.telegram import TelegramMessage, TelegramTarget

_RENDER = RenderConfig.isolated()
_RENDER.markdown_symbol.heading_level_2 = ""
_RENDER.markdown_symbol.unordered_list_item = "•"


def telegram_message(
    target: TelegramTarget,
    markdown: str,
    keyboard: InlineKeyboardMarkup,
    *,
    more_label: str,
) -> TelegramMessage:
    """Format the text and buttons as native Telegram types."""
    text, entities = convert(markdown[:8192], config=_RENDER)
    first, *remaining = split_entities(text, entities, max_utf16_len=3500)
    text, entities = first
    if remaining or len(markdown) > 8192:
        text += f"\n\n… Open {more_label} for the full details."
    native_entities = [
        native
        for entity in entities
        if (native := MessageEntity.de_json(entity.to_dict())) is not None
    ]
    return formatted_message(target, text, native_entities, keyboard)


def formatted_message(
    target: TelegramTarget,
    text: str,
    entities: list[MessageEntity],
    keyboard: InlineKeyboardMarkup,
) -> TelegramMessage:
    if target.emoji_id:
        icon_length = utf16_len(text[0])
        icon = MessageEntity(
            "custom_emoji", 0, icon_length, custom_emoji_id=target.emoji_id
        )
        entities = [icon, *entities]
    return TelegramMessage(target.chat_id, text, entities, keyboard, target.effect_id)


def standard_message(message: TelegramMessage) -> TelegramMessage:
    entities = [entity for entity in message.entities if entity.type != "custom_emoji"]
    keyboard = InlineKeyboardMarkup()
    for row in message.keyboard.keyboard:
        buttons = [
            InlineKeyboardButton(button.text, url=button.url, style=button.style)
            for button in row
        ]
        keyboard.row(*buttons)
    return replace(message, entities=entities, keyboard=keyboard, effect_id=None)
