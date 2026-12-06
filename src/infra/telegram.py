import json
from pathlib import Path

from telebot import TeleBot
from telebot.types import (
    InlineKeyboardMarkup,
    InputMediaPhoto,
    InputRichMessage,
    InputRichMessageMedia,
    LinkPreviewOptions,
    MessageEntity,
)

from src.models.telegram import TelegramMessage


def send_message(bot: TeleBot, message: TelegramMessage) -> int:
    if message.banner:
        if message.rich_markdown:
            return bot.send_rich_message(
                message.chat_id,
                _release_with_banner(message.banner, message.rich_markdown),
                reply_markup=message.keyboard,
            ).message_id
        return bot.send_photo(
            message.chat_id,
            message.banner,
            caption=message.text,
            caption_entities=message.entities,
            reply_markup=message.keyboard,
            timeout=10,
        ).message_id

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


def edit_message(bot: TeleBot, message: TelegramMessage, message_id: int) -> int:
    if message.banner and not message.rich_markdown:
        bot.edit_message_media(
            InputMediaPhoto(
                message.banner, caption=message.text, caption_entities=message.entities
            ),
            chat_id=message.chat_id,
            message_id=message_id,
            reply_markup=message.keyboard,
            timeout=10,
        )
        return message_id
    rich_message = (
        _release_with_banner(message.banner, message.rich_markdown)
        if message.banner and message.rich_markdown
        else None
    )
    bot.edit_message_text(
        text=None if rich_message else message.text,
        chat_id=message.chat_id,
        message_id=message_id,
        entities=None if rich_message else message.entities,
        reply_markup=message.keyboard,
        link_preview_options=LinkPreviewOptions(is_disabled=True),
        timeout=10,
        rich_message=rich_message,
    )
    return message_id


def _release_with_banner(banner: str, markdown: str) -> InputRichMessage:
    return InputRichMessage(
        markdown=f"![](tg://photo?id=banner)\n\n{markdown}",
        media=[InputRichMessageMedia("banner", InputMediaPhoto(banner))],
    )


def write_message(path: Path, message: TelegramMessage) -> None:
    payload = {
        "chat_id": message.chat_id,
        "text": message.text,
        "entities": [entity.to_dict() for entity in message.entities],
        "reply_markup": message.keyboard.to_dict(),
        "message_effect_id": message.effect_id,
    }
    if message.banner:
        payload["banner"] = message.banner
    if message.rich_markdown:
        payload["rich_markdown"] = message.rich_markdown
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
        payload.get("banner"),
        payload.get("rich_markdown"),
    )
