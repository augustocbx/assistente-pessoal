from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Telegram
    telegram_bot_token: str
    mode: Literal["polling", "webhook"] = "polling"
    webhook_url: str = ""
    webhook_secret: str = ""
    webhook_path: str = "/webhook"
    webhook_port: int = 8080

    # Authorization
    allowed_user_ids: list[int] = []

    @field_validator("allowed_user_ids", mode="before")
    @classmethod
    def parse_user_ids(cls, v: str | list) -> list[int]:
        if isinstance(v, list):
            return [int(i) for i in v]
        return [int(i.strip()) for i in str(v).split(",") if i.strip()]

    # LLM
    anthropic_api_key: str
    llm_model: str = "claude-opus-4-5"
    llm_max_tokens: int = 4096
    llm_max_iterations: int = 10
    llm_history_limit: int = 40

    # Database
    database_url: str

    # Gmail
    google_credentials_path: str = "/credentials/credentials.json"
    google_token_path: str = "/credentials/token.json"

    # Timezone
    tz: str = "America/Sao_Paulo"


@lru_cache
def get_settings() -> Settings:
    return Settings()
