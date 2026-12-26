from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/movielens"
    jwt_secret: str = "change-me-to-a-long-random-string-in-prod"
    jwt_expire_minutes: int = 60
    admin_username: str = "admin"
    admin_password: str = "admin"
    demo_username: str = "demo"
    demo_password: str = "demo"
    artifacts_dir: Path = Path("data/artifacts")


settings = Settings()
