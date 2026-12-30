"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent

# Load backend/.env if present (does not override real environment variables)
load_dotenv(BASE_DIR / ".env")
load_dotenv(PROJECT_ROOT / ".env")


def _normalize_database_url(raw_url: str) -> str:
    """Normalize hosted PostgreSQL connection strings (Render/Heroku/Neon)."""
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql+psycopg2://" + url[len("postgres://") :]
    elif url.startswith("postgresql://") and "+psycopg" not in url:
        url = "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


def _parse_origins(raw: str) -> List[str]:
    if not raw.strip():
        return ["*"]
    return [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()]


class Settings:
    """Runtime settings for TransitFlow API."""

    def __init__(self) -> None:
        self.app_name: str = os.getenv(
            "APP_NAME", "TransitFlow – Smart Public Transport Data Analytics API"
        )
        self.app_version: str = os.getenv("APP_VERSION", "1.0.0")
        self.environment: str = os.getenv("ENVIRONMENT", "development")

        default_sqlite_path = (BASE_DIR / "transitflow_local.db").as_posix()
        raw_db_url = (os.getenv("DATABASE_URL") or "").strip() or f"sqlite:///{default_sqlite_path}"
        self.database_url: str = _normalize_database_url(raw_db_url)
        self.is_postgres: bool = self.database_url.startswith("postgresql")

        static_env = (os.getenv("STATIC_DIR") or "").strip()
        self.static_dir: Path | None = Path(static_env) if static_env else None

        raw_origins = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://localhost:3000",
        )
        self.cors_origins: List[str] = _parse_origins(raw_origins)

        self.auto_seed: bool = os.getenv("AUTO_SEED_DEMO", "true").lower() in (
            "1",
            "true",
            "yes",
        )
        self.max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "25"))
        self.on_time_threshold_min: int = int(os.getenv("ON_TIME_THRESHOLD_MIN", "5"))
        self.sample_csv_path: Path = Path(
            os.getenv("SAMPLE_CSV_PATH", str(PROJECT_ROOT / "data" / "sample_data.csv"))
        )
        self.data_lake_dir: Path = Path(
            os.getenv("DATA_LAKE_DIR", str(PROJECT_ROOT / "data"))
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
