import json
from typing import Annotated
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    PROJECT_NAME: str = "Real-Time Social Platform"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@127.0.0.1:5434/social_platform"
    REDIS_URL: str = "redis://127.0.0.1:6379/0"

    JWT_SECRET_KEY: str = "dev-secret-key-change-in-production-32chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    LIKE_STREAM_KEY: str = "likes:stream"
    LIKE_CONSUMER_GROUP: str = "likes_group"
    EVENTS_CHANNEL: str = "social:events"

    RUN_EMBEDDED_WORKER: bool = False
    SEED_DEMO_DATA: bool = False

    CORS_ORIGINS: Annotated[list[str], NoDecode] = [
        "http://localhost:5173",
        "http://localhost:3000",
    ]

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Ensure managed Postgres URLs (e.g. Neon/Render/Railway) work with asyncpg."""
        if not isinstance(value, str):
            return value

        url = value.strip()
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+asyncpg://", 1)
        elif url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)

        parsed = urlparse(url)
        if not parsed.query:
            return url

        new_params: list[tuple[str, str]] = []
        has_ssl = False
        for key, val in parse_qsl(parsed.query, keep_blank_values=True):
            lower_key = key.lower()
            if lower_key == "channel_binding":
                continue
            if lower_key == "sslmode":
                if val.lower() in ("require", "verify-ca", "verify-full", "prefer"):
                    new_params.append(("ssl", "require"))
                    has_ssl = True
                continue
            if lower_key == "ssl":
                has_ssl = True
            new_params.append((key, val))

        if not has_ssl and parsed.query and "sslmode=disable" in parsed.query.lower():
            pass

        return urlunparse(parsed._replace(query=urlencode(new_params)))

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> list[str]:
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                return [str(item) for item in json.loads(stripped)]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(item) for item in value]
        return ["http://localhost:5173", "http://localhost:3000"]


settings = Settings()
