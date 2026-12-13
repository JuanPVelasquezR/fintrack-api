from pydantic import computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL
from typing import Literal

class Settings(BaseSettings):
    APP_NAME: str = "FinTrack API"
    ENVIRONMENT: Literal["development", "staging", "production", "testing"] = "development"
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf8",
        extra="ignore",
    )

    @computed_field
    @property
    def database_url(self) -> str:

        database_url = URL.create(
            drivername = "postgresql+psycopg",
            username = self.POSTGRES_USER,
            password = self.POSTGRES_PASSWORD,
            host = self.POSTGRES_HOST,
            port = self.POSTGRES_PORT,
            database = self.POSTGRES_DB,
        )
        return database_url.render_as_string(hide_password=False)

settings = Settings()