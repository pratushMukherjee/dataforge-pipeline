"""App settings via pydantic-settings."""
from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    db_url: str = "sqlite:///./dataforge.db"
    broker_url: str = "memory://"
    celery_task_always_eager: bool = True
    min_tokens: int = 50
    max_tokens: int = 5000
    minhash_threshold: float = 0.8
    # 0.85 chosen so handcrafted paraphrase fixtures reliably trigger semantic dedup.
    semantic_threshold: float = 0.85
    accepted_languages: list[str] = Field(default_factory=lambda: ["en"])
    user_agent: str = "DataForgeBot/0.1"
    per_domain_delay_sec: float = 1.0
    seed_on_startup: bool = True


settings = Settings()
