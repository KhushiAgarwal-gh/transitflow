"""Database schema initialization and optional demo seeding."""

from __future__ import annotations

import logging
import time

from sqlalchemy import func

from app.config import get_settings
from app.database.session import Base, SessionLocal, engine
from app.models import Trip  # noqa: F401 - ensures models register on Base.metadata
from app.pipeline.etl import run_medallion_pipeline

logger = logging.getLogger("transitflow.db")


def init_db(seed_demo_if_empty: bool = True) -> None:
    """Create all database tables and optionally seed the synthetic demo dataset."""
    settings = get_settings()
    max_attempts = 15 if settings.is_postgres else 1
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            Base.metadata.create_all(bind=engine)
            last_exc = None
            break
        except Exception as exc:
            last_exc = exc
            logger.warning(
                "Database not ready yet (attempt %d/%d): %s",
                attempt,
                max_attempts,
                exc,
            )
            if attempt < max_attempts:
                time.sleep(2)
    if last_exc is not None:
        raise last_exc

    if not (seed_demo_if_empty and settings.auto_seed):
        return

    db = SessionLocal()
    try:
        trip_count = db.query(func.count(Trip.id)).scalar() or 0
        if trip_count == 0 and settings.sample_csv_path.exists():
            logger.info("Database is empty. Seeding synthetic demo data from %s", settings.sample_csv_path)
            raw_bytes = settings.sample_csv_path.read_bytes()
            run_medallion_pipeline(
                db=db,
                raw_bytes=raw_bytes,
                source_filename=settings.sample_csv_path.name,
                mode="replace",
                engine_name="pandas",
            )
            logger.info("Demo dataset seeded through Bronze -> Silver -> Gold pipeline.")
    finally:
        db.close()
