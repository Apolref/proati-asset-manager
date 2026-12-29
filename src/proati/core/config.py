"""Application settings loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "sqlite:///./proati_local.db"
    app_env: str = "development"
    log_level: str = "INFO"
    app_title: str = "PROATI Asset Manager API"
    app_version: str = "0.1.0"
    school_name: str = "PROATI — Gestão Escolar de TI"


@lru_cache
def get_settings() -> Settings:
    return Settings()
