from dataclasses import replace

import pyromark
from telebot.types import InlineKeyboardButton, InlineKeyboardMarkup, MessageEntity
from telegramify_markdown import convert
from telegramify_markdown.config import RenderConfig
from telegramify_markdown.converter import STANDARD_OPTIONS
from telegramify_markdown.entity import MessageEntity as MarkdownEntity
from telegramify_markdown.entity import utf16_len

from src.models.telegram import TelegramMessage, TelegramTarget

_RENDER = RenderConfig.isolated()
_RENDER.markdown_symbol.heading_level_1 = ""
_RENDER.markdown_symbol.heading_level_2 = ""
_RENDER.markdown_symbol.heading_level_3 = ""
_RENDER.markdown_symbol.heading_level_4 = ""
_RENDER.markdown_symbol.unordered_list_item = "•"
_MESSAGE_LIMIT = 4096
_CAPTION_LIMIT = 1024
_MORE = "… Read the full release notes on GitHub."
_CODE_TYPES = {"code", "pre"}


def telegram_message(
    target: TelegramTarget,
    markdown: str,
    keyboard: InlineKeyboardMarkup,
    *,
    banner: str | None = None,
) -> TelegramMessage:
    """Format the text and buttons as native Telegram types."""
    markdown = _join_wrapped_lines(markdown)
    text, entities = convert(markdown, latex_escape=False, config=_RENDER)
    rich_markdown = markdown if banner and utf16_len(text) > _CAPTION_LIMIT else None
    text, entities = _excerpt(text, entities)
    native_entities = [
        native
        for entity in _separate_code(entities)
        if (native := MessageEntity.de_json(entity.to_dict())) is not None
    ]
    message = formatted_message(target, text, native_entities, keyboard)
    return replace(message, banner=banner, rich_markdown=rich_markdown)


def _join_wrapped_lines(markdown: str) -> str:
    source = markdown.encode()
    parts = []
    cursor = 0
    for event, span in pyromark.events_with_range(markdown, options=STANDARD_OPTIONS):
        if event != "SoftBreak":
            continue
        start, end = span["start"], span["end"]
        while source[end : end + 1] in (b" ", b"\t"):
            end += 1
        if source[end : end + 1] == b">":
            continue
        parts.extend((source[cursor:start], b" "))
        cursor = end
    parts.append(source[cursor:])
    return b"".join(parts).decode()


def _excerpt(
    text: str, entities: list[MarkdownEntity]
) -> tuple[str, list[MarkdownEntity]]:
    if utf16_len(text) <= _MESSAGE_LIMIT:
        return text, entities

    encoded = text.encode("utf-16-le")
    budget = _MESSAGE_LIMIT - utf16_len(f"\n\n{_MORE}")
    excerpt = encoded[: budget * 2].decode("utf-16-le", errors="ignore")
    # Prefer a complete paragraph or line near Telegram's limit.
    for separator in ("\n\n", "\n", " "):
        boundary = excerpt.rfind(separator, max(0, len(excerpt) - 350))
        if boundary != -1:
            excerpt = excerpt[:boundary]
            break
    cutoff = utf16_len(excerpt)
    for entity in entities:
        if (
            entity.type in _CODE_TYPES
            and entity.offset < cutoff < entity.offset + entity.length
        ):
            cutoff = entity.offset
    excerpt = encoded[: cutoff * 2].decode("utf-16-le").rstrip()
    cutoff = utf16_len(excerpt)
    visible = [
        replace(entity, length=min(entity.length, cutoff - entity.offset))
        for entity in entities
        if entity.offset < cutoff
    ]
    return f"{excerpt}\n\n{_MORE}", visible


def _separate_code(entities: list[MarkdownEntity]) -> list[MarkdownEntity]:
    # Telegram doesn't allow code and pre entities to overlap other formatting.
    code = sorted(
        (entity for entity in entities if entity.type in _CODE_TYPES),
        key=lambda entity: entity.offset,
    )
    result = list(code)
    for entity in entities:
        if entity.type in _CODE_TYPES:
            continue
        start = entity.offset
        end = start + entity.length
        for snippet in code:
            snippet_end = snippet.offset + snippet.length
            if snippet_end <= start:
                continue
            if snippet.offset >= end:
                break
            if entity.type in {"blockquote", "expandable_blockquote"}:
                start = end
                break
            if start < snippet.offset:
                result.append(
                    replace(entity, offset=start, length=snippet.offset - start)
                )
            start = snippet_end
        if start < end:
            result.append(replace(entity, offset=start, length=end - start))
    return sorted(result, key=lambda entity: (entity.offset, -entity.length))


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
