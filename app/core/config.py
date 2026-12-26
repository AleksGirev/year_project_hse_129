from __future__ import annotations

from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_JWT_SECRET = "change-me-to-a-long-random-string-in-prod"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/movielens"
    jwt_secret: str = DEFAULT_JWT_SECRET
    jwt_expire_minutes: int = 60
    admin_username: str = "admin"
    admin_password: str = "admin"
    demo_username: str = "demo"
    demo_password: str = "demo"
    artifacts_dir: Path = Path("data/artifacts")
    dev_mode: bool = False

    @model_validator(mode="after")
    def check_secrets_or_dev_mode(self) -> Settings:
        if self.dev_mode:
            return self
        if (
            self.jwt_secret == DEFAULT_JWT_SECRET
            or self.admin_password == "admin"
            or self.demo_password == "demo"
        ):
            raise ValueError(
                "Set JWT_SECRET, ADMIN_PASSWORD and DEMO_PASSWORD in the environment, "
                "or set DEV_MODE=true"
            )
        return self


settings = Settings()
