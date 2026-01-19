"""Application configuration using pydantic-settings."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Server
    host: str = Field(default="0.0.0.0", alias="BACKEND_HOST")
    port: int = Field(default=8765, alias="BACKEND_PORT")
    debug: bool = Field(default=False, alias="DEBUG")

    # Database
    database_url: str = Field(
        default="sqlite+aiosqlite:///./data/news_recsys.db",
        alias="DATABASE_URL",
    )

    # OpenAI API
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_base_url: str | None = Field(default=None, alias="OPENAI_BASE_URL")
    embedding_model: str = Field(
        default="text-embedding-3-small",
        alias="EMBEDDING_MODEL",
    )

    # Scoring
    scoring_threshold_high: float = Field(default=8.0, alias="SCORING_THRESHOLD_HIGH")
    scoring_threshold_medium: float = Field(default=6.0, alias="SCORING_THRESHOLD_MEDIUM")

    # Collectors
    hackernews_poll_interval: int = Field(default=60, alias="HACKERNEWS_POLL_INTERVAL")
    rss_poll_interval: int = Field(default=300, alias="RSS_POLL_INTERVAL")
    weibo_poll_interval: int = Field(default=120, alias="WEIBO_POLL_INTERVAL")
    github_poll_interval: int = Field(default=600, alias="GITHUB_POLL_INTERVAL")

    # RLHF
    rlhf_retrain_hour: int = Field(default=3, alias="RLHF_RETRAIN_HOUR")
    rlhf_min_samples: int = Field(default=100, alias="RLHF_MIN_SAMPLES")

    # Paths
    data_dir: Path = Field(default=Path("./data"), alias="DATA_DIR")
    models_dir: Path = Field(default=Path("./models"), alias="MODELS_DIR")

    # Keywords for V1.0 scoring (comma-separated)
    keywords_whitelist: str = Field(
        default="LLM,GPT,Claude,Anthropic,OpenAI,Rust,Python,AI,机器学习,深度学习,A股,港股,美股,创业,融资,IPO",
        alias="KEYWORDS_WHITELIST",
    )

    @property
    def keywords_list(self) -> list[str]:
        """Parse comma-separated keywords into a list."""
        return [k.strip() for k in self.keywords_whitelist.split(",") if k.strip()]

    def get_log_level(self) -> Literal["DEBUG", "INFO", "WARNING", "ERROR"]:
        """Get log level based on debug setting."""
        return "DEBUG" if self.debug else "INFO"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
