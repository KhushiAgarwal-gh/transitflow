"""
Initialize TransitFlow database schema and seed the synthetic demo dataset
through the full Bronze -> Silver -> Gold ETL pipeline.

Usage:
    python scripts/seed_database.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database.session import Base, SessionLocal, engine  # noqa: E402
from app.models import *  # noqa: E402, F403
from app.pipeline.etl import run_medallion_pipeline  # noqa: E402
from generate_sample_data import generate_dataset  # noqa: E402


def main() -> None:
    sample_csv = ROOT_DIR / "data" / "sample_data.csv"
    if not sample_csv.exists():
        print("sample_data.csv not found; generating synthetic demo dataset...")
        generate_dataset(sample_csv)

    print("Creating database tables...")
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        raw_bytes = sample_csv.read_bytes()
        run = run_medallion_pipeline(
            db=db,
            raw_bytes=raw_bytes,
            source_filename=sample_csv.name,
            mode="replace",
            engine_name="pandas",
        )
        print(
            f"Seed complete! Run ID={run.id} | "
            f"Ingested={run.records_ingested}, Bronze={run.bronze_count}, "
            f"Silver={run.silver_count}, Gold={run.gold_count}, "
            f"Duplicates={run.duplicate_records}, Invalid={run.invalid_records}, "
            f"Imputed={run.missing_values_imputed}, Duration={run.duration_ms}ms"
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
