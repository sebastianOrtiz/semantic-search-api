"""
Application settings loaded from environment variables.

Pydantic-Settings validates and coerces every variable at startup so the
service fails fast with a clear error message rather than crashing later
with a confusing ``KeyError``.

Usage::

    from src.core.config import settings
    print(settings.DATABASE_URL)
"""

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Centralised configuration backed by environment variables.

    All variables can be set via a ``.env`` file in the project root or
    injected directly into the process environment (e.g., Docker secrets).
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # ------------------------------------------------------------------
    # Application
    # ------------------------------------------------------------------
    APP_NAME: str = "Semantic Search API"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = Field(default="development", pattern="^(development|staging|production)$")
    DEBUG: bool = False
    ALLOWED_ORIGINS: str = "http://localhost:4200,http://localhost:3000"

    @property
    def allowed_origins_list(self) -> list[str]:
        """Return origins as a list, splitting on commas."""
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    # ------------------------------------------------------------------
    # Database (PostgreSQL — schema: search)
    # ------------------------------------------------------------------
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://sebasing:devpassword@localhost:5432/sebasing_dev"
    )
    DB_SCHEMA: str = "search"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def ensure_asyncpg_driver(cls, v: str) -> str:
        """Replace the plain ``postgresql://`` scheme with the async driver."""
        if isinstance(v, str) and v.startswith("postgresql://"):
            return v.replace("postgresql://", "postgresql+asyncpg://", 1)
        return v

    # ------------------------------------------------------------------
    # ChromaDB
    # ------------------------------------------------------------------
    CHROMADB_HOST: str = "chromadb"
    CHROMADB_PORT: int = 8000

    # ------------------------------------------------------------------
    # Embedding model (sentence-transformers, runs locally)
    # ------------------------------------------------------------------
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"

    # ------------------------------------------------------------------
    # Text chunking
    # ------------------------------------------------------------------
    CHUNK_SIZE: int = 500
    CHUNK_OVERLAP: int = 50

    # ------------------------------------------------------------------
    # Server
    # ------------------------------------------------------------------
    HOST: str = "0.0.0.0"  # noqa: S104 — intentional: listens on all interfaces inside Docker
    HTTP_PORT: int = 8082
    WORKERS: int = 1


@lru_cache
def get_settings() -> Settings:
    """
    Return a cached singleton of the application settings.

    The ``lru_cache`` decorator ensures the ``.env`` file is read only once,
    making this safe to call from anywhere without performance concerns.
    """
    return Settings()


settings: Settings = get_settings()
