from pathlib import Path
from typing import Annotated

from pydantic import Field, PositiveInt, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.models.project import Project

TelegramID = Annotated[str, Field(pattern=r"^[0-9]+$")]
Channel = Annotated[str, Field(pattern=r"^(@[A-Za-z0-9_]{5,32}|-100[0-9]+)$")]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    projects: dict[str, Project] = Field(
        default_factory=dict, validation_alias="PAPILIO_PROJECTS"
    )
    channel: Channel | None = Field(default=None, validation_alias="TELEGRAM_CHANNEL")
    owner_chat_id: PositiveInt | None = Field(
        default=None, validation_alias="TELEGRAM_OWNER_CHAT_ID"
    )
    bot_token: SecretStr | None = Field(
        default=None, validation_alias="TELEGRAM_BOT_TOKEN"
    )
    github_token: SecretStr | None = Field(
        default=None, validation_alias="GITHUB_TOKEN"
    )
    event_name: str | None = Field(default=None, validation_alias="GITHUB_EVENT_NAME")
    event_file: Path | None = Field(default=None, validation_alias="GITHUB_EVENT_PATH")
    repository: str | None = Field(default=None, validation_alias="GITHUB_REPOSITORY")
    github_output: Path | None = Field(default=None, validation_alias="GITHUB_OUTPUT")
    colored_buttons: bool = Field(
        default=True, validation_alias="TELEGRAM_BUTTON_STYLES"
    )
    channel_emoji: TelegramID | None = Field(
        default=None, validation_alias="TELEGRAM_CHANNEL_CUSTOM_EMOJI_ID"
    )
    owner_emoji: TelegramID | None = Field(
        default=None, validation_alias="TELEGRAM_OWNER_CUSTOM_EMOJI_ID"
    )
    owner_effect: TelegramID | None = Field(
        default=None, validation_alias="TELEGRAM_OWNER_MESSAGE_EFFECT_ID"
    )

    @field_validator("projects")
    @classmethod
    def repository_names(cls, projects: dict[str, Project]) -> dict[str, Project]:
        names = {name.casefold(): project for name, project in projects.items()}
        if len(names) != len(projects):
            raise ValueError("Configure each repository once")
        return names


def load_settings(env_file: str | Path | None) -> Settings:
    return Settings.model_validate({"_env_file": env_file})
