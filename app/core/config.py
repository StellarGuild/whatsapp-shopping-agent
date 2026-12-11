"""Validated configuration from environment variables and an optional .env file."""

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SHOPPING_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="WhatsApp Shopping Assistant", min_length=1)
    environment: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    cetrogar_enabled: bool = True
    cetrogar_cache_ttl_seconds: int = Field(default=3600, ge=0, le=86400)
    cetrogar_request_timeout_seconds: float = Field(default=15, gt=0, le=60, allow_inf_nan=False)
    cetrogar_operation_timeout_seconds: float = Field(default=60, gt=0, le=120, allow_inf_nan=False)
    cetrogar_max_requests: int = Field(default=12, ge=1, le=20)
    cetrogar_max_sitemaps: int = Field(default=7, ge=1, le=7)
    cetrogar_max_candidates: int = Field(default=10, ge=1, le=10)
    cetrogar_max_response_bytes: int = Field(default=4_000_000, ge=1024, le=8_000_000)
    search_timeout_seconds: float = Field(default=60, gt=0, le=120, allow_inf_nan=False)
    search_discovery_timeout_seconds: float = Field(default=30, gt=0, le=120, allow_inf_nan=False)
    search_max_http_requests: int = Field(default=18, ge=1, le=30)
    search_max_detail_lookups: int = Field(default=6, ge=1, le=10)
    search_offer_max_age_seconds: int = Field(default=300, ge=1, le=3600)
