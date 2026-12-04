"""Application configuration loaded from environment variables (or a ``.env`` file)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings. Every value can be overridden with an ``NKD_``-prefixed env var."""

    model_config = SettingsConfigDict(
        env_prefix="NKD_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "NK Downloader"
    environment: str = "development"
    log_level: str = "INFO"

    # Comma separated list of allowed CORS origins ("*" is not recommended in production).
    cors_origins: Annotated[list[str], NoDecode] = Field(default_factory=lambda: ["http://localhost:5173"])

    # Rate limiting (per client IP, sliding window).
    rate_limit_requests: int = Field(default=30, ge=1)
    rate_limit_window_seconds: int = Field(default=60, ge=1)
    # Trust the X-Forwarded-For header when running behind a reverse proxy.
    trust_proxy_headers: bool = False

    # Media processing.
    max_url_length: int = Field(default=2048, ge=64)
    max_filesize_mb: int = Field(default=500, ge=1)
    max_concurrent_downloads: int = Field(default=3, ge=1)
    extraction_timeout_seconds: int = Field(default=30, ge=1)
    metadata_cache_ttl_seconds: int = Field(default=300, ge=0)
    download_dir: Path | None = None

    # Optional path to the compiled frontend (``frontend/dist``) to serve from the API.
    frontend_dist: Path | None = None

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                return json.loads(stripped)
            return [item.strip() for item in stripped.split(",") if item.strip()]
        return value

    @field_validator("log_level")
    @classmethod
    def _upper_log_level(cls, value: str) -> str:
        return value.upper()

    @property
    def max_filesize_bytes(self) -> int:
        return self.max_filesize_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
