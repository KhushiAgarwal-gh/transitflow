# TransitFlow System Architecture

## High-Level Overview

TransitFlow follows a **decoupled full-stack architecture** powered by a **Bronze → Silver → Gold Medallion Data Pipeline**.

```mermaid
flowchart LR
    U[User / Analyst] --> FE[React + Vite Dashboard<br/>Vercel]
    FE -->|Axios REST /api/*| API[FastAPI Backend<br/>Render]
    API --> ETL[Medallion ETL Engine<br/>Pandas]
    API --> DB[(PostgreSQL<br/>Hosted DB)]
    ETL --> B[(Bronze Layer<br/>bronze_records)]
    B --> S[(Silver Layer<br/>silver_records + trips)]
    S --> G[(Gold Layer<br/>daily / route / hourly summaries)]
    G --> DB
    CLI[Batch CLI] -.->|Optional Distributed Mode| SP[PySpark ETL<br/>pyspark_etl.py]
    SP -.-> PQ[(Parquet Data Lake<br/>bronze / silver / gold)]
```

## Medallion Architecture Layers

### 1. Bronze Layer (`bronze_records`)
- Stores raw CSV rows verbatim as JSON payloads (`raw_payload`), preserving `batch_id`, `row_number`, `source_filename`, and `ingested_at`.
- Enables full auditability, debugging, and replay without re-uploading source files.
- Uploaded CSV file bytes are also persisted in `uploaded_datasets.raw_content` so cloud deployments with ephemeral disks (such as Render) never lose uploaded datasets.

### 2. Silver Layer (`silver_records` & serving `trips`, `routes`)
- Deduplicates rows on `(trip_id, service_date)`.
- Strictly validates required fields, dates, `HH:MM` time formats, positive durations, non-negative passenger counts, and capacity outlier bounds.
- Rejects invalid records and logs structured rejection samples (`row_number`, `trip_id`, `route_id`, `reason`) inside `pipeline_runs.quality_report_json`.
- Imputes recoverable missing values (e.g., blank passenger counts using route-level median; missing arrival time computed from departure time + duration).
- Enriches records with `departure_hour`, `peak_period`, `is_on_time`, `delay_category`, and `utilization_pct`.

### 3. Gold Layer (`gold_daily_summaries`, `gold_route_summaries`, `gold_hourly_summaries`)
- Pre-aggregates operational metrics for fast dashboard rendering and CSV report exports:
  - **Daily Summaries**: Trips, passengers, avg delay, max delay, on-time %, utilization % per `(service_date, route_id)`.
  - **Route Summaries**: Overall KPIs plus automated performance tier (`Excellent`, `Good`, `Needs Attention`, `Critical`).
  - **Hourly Summaries**: Demand and delay profile by `(departure_hour, route_id)`.

## Honest Scope Notes
- **Demo Dataset**: The bundled `data/sample_data.csv` is **synthetic demo data** clearly tagged with `data_source = SYNTHETIC_DEMO`. It intentionally includes duplicates, missing values, and invalid records so the Bronze → Silver cleaning metrics are transparently observable.
- **PySpark vs. Azure Databricks**: `backend/app/pipeline/pyspark_etl.py` runs Apache Spark in `local[*]` mode to produce partitioned Parquet Bronze/Silver/Gold layers. It is designed to be portable to Databricks/EMR, but **no live Azure Databricks workspace is connected by default**.
