from dataclasses import dataclass

from telebot.types import InlineKeyboardMarkup, MessageEntity


@dataclass(frozen=True, slots=True)
class TelegramTarget:
    chat_id: str | int
    colored_buttons: bool = True
    emoji_id: str | None = None
    effect_id: str | None = None


@dataclass(frozen=True, slots=True)
class TelegramMessage:
    chat_id: str | int
    text: str
    entities: list[MessageEntity]
    keyboard: InlineKeyboardMarkup
    effect_id: str | None = None
    banner: str | None = None
    rich_markdown: str | None = None
