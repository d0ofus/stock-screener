from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "US Stock Scanner API"
    env: str = "dev"
    secret_key: str = "change-me"
    access_token_expire_minutes: int = 60 * 24
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/stock_scanner"
    redis_url: str = "redis://localhost:6379/0"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    cors_origin_regex: str | None = r"https://.*\.vercel\.app"
    single_user_mode: bool = False
    single_user_email: str = "trader@example.com"
    single_user_password: str = "password123"
    scan_cache_seconds: int = 60
    scan_time_bucket_seconds: int = 15
    scan_page_size: int = 500
    scan_max_rows: int = 15000
    scan_concurrency: int = 4
    scan_retry_attempts: int = 3
    scan_retry_wait_seconds: int = 2
    default_timezone: str = "Australia/Melbourne"
    enable_tradingview_sync: bool = True
    tradingview_watchlist_sync_interval_minutes: int = 30
    tradingview_alert_email_poll_interval_minutes: int = 1


@lru_cache
def get_settings() -> Settings:
    return Settings()

