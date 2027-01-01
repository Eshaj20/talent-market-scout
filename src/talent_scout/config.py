from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.1-flash-lite"
    gemini_max_retries: int = Field(default=3, ge=0, le=6)
    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    adzuna_country: str = "in"
    job_api_provider: Literal["adzuna", "remotive"] = "adzuna"
    min_relevant_postings: int = Field(default=20, ge=1, le=500)
    max_fetch_retries: int = Field(default=2, ge=0, le=5)
    max_tool_calls_per_attempt: int = Field(default=4, ge=1, le=4)
    analysis_batch_size: int = Field(default=100, ge=10, le=200)
    request_timeout_seconds: float = Field(default=20.0, ge=1, le=120)
    checkpoint_db_path: str = "talent_scout_checkpoints.sqlite"
    checkpoint_backend: Literal["sqlite", "postgres", "memory"] = "sqlite"
    checkpoint_postgres_dsn: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
