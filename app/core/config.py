from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "FastAPI Geospatial Data Service"
    app_version: str = "0.1.0"
    environment: str = "local"
    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/geospatial_service"
    )
    sql_echo: bool = False
    create_tables_on_startup: bool = True
    seed_database_on_startup: bool = True
    sample_dataset_path: Path = PROJECT_ROOT / "data" / "sample_flight_weather.csv"


@lru_cache
def get_settings() -> Settings:
    return Settings()
