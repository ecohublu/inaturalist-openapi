from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(alias="DATABASE_URL")
    inaturalist_base_url: str = Field(
        default="https://api.inaturalist.org/v1",
        alias="INATURALIST_BASE_URL",
    )
    inaturalist_access_token: str | None = Field(
        default=None,
        alias="INATURALIST_ACCESS_TOKEN",
    )
    default_project_id: int | None = Field(default=None, alias="DEFAULT_PROJECT_ID")
    request_timeout_seconds: int = Field(default=30, alias="REQUEST_TIMEOUT_SECONDS")


def load_settings() -> Settings:
    return Settings()
