from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "local"
    database_url: str = "sqlite:///./apex_close.db"
    redis_broker_url: str = "redis://localhost:6379/0"
    redis_result_url: str = "redis://localhost:6379/1"
    redis_state_url: str = "redis://localhost:6379/2"
    google_api_key: str = Field(default="", repr=False)
    gemini_model: str = "gemini-2.0-flash"
    gemini_complex_model: str = "gemini-2.0-flash"
    llm_max_output_tokens: int = 1200
    llm_daily_call_limit: int = 100
    app_timezone: str = "America/New_York"
    data_dir: str = "./data/assignment1_data"
    email_mode: str = "capture"
    resend_api_key: str = Field(default="", repr=False)
    email_from: str = "close-bot@localhost"
    demo_recipient: str = "demo@example.com"
    base_url: str = "http://localhost:8000"
    demo_mode: bool = True

    model_config = SettingsConfigDict(env_file=".env", env_prefix="", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
