-- TransitFlow PostgreSQL Schema Reference Migration (001_initial_schema.sql)
-- Matches SQLAlchemy models in backend/app/models/transport.py

CREATE TABLE IF NOT EXISTS uploaded_datasets (
    id VARCHAR(36) PRIMARY KEY,
    filename VARCHAR(255) NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    row_count INTEGER NOT NULL DEFAULT 0,
    column_count INTEGER NOT NULL DEFAULT 0,
    columns_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    validation_summary_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_valid_schema BOOLEAN NOT NULL DEFAULT FALSE,
    is_demo_data BOOLEAN NOT NULL DEFAULT FALSE,
    status VARCHAR(32) NOT NULL DEFAULT 'uploaded',
    raw_content BYTEA,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_uploaded_datasets_created_at ON uploaded_datasets (created_at);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    id VARCHAR(36) PRIMARY KEY,
    dataset_id VARCHAR(36) REFERENCES uploaded_datasets(id) ON DELETE SET NULL,
    source_filename VARCHAR(255) NOT NULL,
    engine VARCHAR(32) NOT NULL DEFAULT 'pandas',
    mode VARCHAR(20) NOT NULL DEFAULT 'replace',
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    is_demo_data BOOLEAN NOT NULL DEFAULT FALSE,
    records_ingested INTEGER NOT NULL DEFAULT 0,
    bronze_count INTEGER NOT NULL DEFAULT 0,
    silver_count INTEGER NOT NULL DEFAULT 0,
    gold_count INTEGER NOT NULL DEFAULT 0,
    duplicate_records INTEGER NOT NULL DEFAULT 0,
    invalid_records INTEGER NOT NULL DEFAULT 0,
    missing_values_imputed INTEGER NOT NULL DEFAULT 0,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    error_message TEXT,
    quality_report_json JSONB NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX IF NOT EXISTS ix_pipeline_runs_status ON pipeline_runs (status);
CREATE INDEX IF NOT EXISTS ix_pipeline_runs_started_at ON pipeline_runs (started_at);

CREATE TABLE IF NOT EXISTS bronze_records (
    id SERIAL PRIMARY KEY,
    batch_id VARCHAR(36) NOT NULL REFERENCES pipeline_runs(id) ON DELETE CASCADE,
    row_number INTEGER NOT NULL,
    source_filename VARCHAR(255) NOT NULL,
    raw_payload JSONB NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_bronze_batch_row ON bronze_records (batch_id, row_number);

CREATE TABLE IF NOT EXISTS silver_records (
    id SERIAL PRIMARY KEY,
    batch_id VARCHAR(36) NOT NULL REFERENCES pipeline_runs(id) ON DELETE CASCADE,
    trip_id VARCHAR(64) NOT NULL,
    route_id VARCHAR(32) NOT NULL,
    route_name VARCHAR(120) NOT NULL,
    route_type VARCHAR(40) NOT NULL DEFAULT 'Bus',
    origin VARCHAR(120) NOT NULL DEFAULT 'Origin Stop',
    destination VARCHAR(120) NOT NULL DEFAULT 'Terminal Stop',
    vehicle_id VARCHAR(40) NOT NULL DEFAULT 'VEH-00',
    vehicle_capacity INTEGER NOT NULL DEFAULT 60,
    service_date DATE NOT NULL,
    departure_time VARCHAR(8) NOT NULL,
    arrival_time VARCHAR(8) NOT NULL,
    departure_hour INTEGER NOT NULL,
    peak_period VARCHAR(24) NOT NULL,
    passenger_count INTEGER NOT NULL,
    scheduled_duration_min INTEGER NOT NULL,
    actual_duration_min INTEGER NOT NULL,
    delay_min INTEGER NOT NULL,
    is_on_time BOOLEAN NOT NULL,
    delay_category VARCHAR(32) NOT NULL,
    utilization_pct DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    had_imputation BOOLEAN NOT NULL DEFAULT FALSE,
    data_source VARCHAR(40) NOT NULL DEFAULT 'UPLOADED_CSV',
    cleaned_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_silver_date_route ON silver_records (service_date, route_id);

CREATE TABLE IF NOT EXISTS routes (
    route_id VARCHAR(32) PRIMARY KEY,
    route_name VARCHAR(120) NOT NULL,
    route_type VARCHAR(40) NOT NULL DEFAULT 'Bus',
    origin VARCHAR(120) NOT NULL DEFAULT 'Origin Stop',
    destination VARCHAR(120) NOT NULL DEFAULT 'Terminal Stop',
    avg_capacity INTEGER NOT NULL DEFAULT 60,
    scheduled_duration_min INTEGER NOT NULL DEFAULT 35,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_routes_route_type ON routes (route_type);

CREATE TABLE IF NOT EXISTS trips (
    id SERIAL PRIMARY KEY,
    trip_id VARCHAR(64) NOT NULL,
    route_id VARCHAR(32) NOT NULL REFERENCES routes(route_id) ON DELETE CASCADE,
    vehicle_id VARCHAR(40) NOT NULL DEFAULT 'VEH-00',
    vehicle_capacity INTEGER NOT NULL DEFAULT 60,
    service_date DATE NOT NULL,
    departure_time VARCHAR(8) NOT NULL,
    arrival_time VARCHAR(8) NOT NULL,
    departure_hour INTEGER NOT NULL,
    peak_period VARCHAR(24) NOT NULL,
    is_weekend BOOLEAN NOT NULL DEFAULT FALSE,
    passenger_count INTEGER NOT NULL,
    scheduled_duration_min INTEGER NOT NULL,
    actual_duration_min INTEGER NOT NULL,
    delay_min INTEGER NOT NULL,
    is_on_time BOOLEAN NOT NULL,
    delay_category VARCHAR(32) NOT NULL,
    utilization_pct DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    data_source VARCHAR(40) NOT NULL DEFAULT 'UPLOADED_CSV',
    batch_id VARCHAR(36) NOT NULL,
    CONSTRAINT uq_trip_service_date UNIQUE (trip_id, service_date)
);
CREATE INDEX IF NOT EXISTS ix_trips_date_route ON trips (service_date, route_id);
CREATE INDEX IF NOT EXISTS ix_trips_delay_route ON trips (route_id, delay_min);

CREATE TABLE IF NOT EXISTS gold_daily_summaries (
    id SERIAL PRIMARY KEY,
    service_date DATE NOT NULL,
    route_id VARCHAR(32) NOT NULL,
    route_name VARCHAR(120) NOT NULL,
    route_type VARCHAR(40) NOT NULL,
    total_trips INTEGER NOT NULL,
    total_passengers INTEGER NOT NULL,
    avg_passengers_per_trip DOUBLE PRECISION NOT NULL,
    avg_delay_min DOUBLE PRECISION NOT NULL,
    max_delay_min INTEGER NOT NULL,
    on_time_trips INTEGER NOT NULL,
    delayed_trips INTEGER NOT NULL,
    on_time_pct DOUBLE PRECISION NOT NULL,
    avg_utilization_pct DOUBLE PRECISION NOT NULL,
    computed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_gold_daily_date_route UNIQUE (service_date, route_id)
);

CREATE TABLE IF NOT EXISTS gold_route_summaries (
    route_id VARCHAR(32) PRIMARY KEY,
    route_name VARCHAR(120) NOT NULL,
    route_type VARCHAR(40) NOT NULL,
    origin VARCHAR(120) NOT NULL,
    destination VARCHAR(120) NOT NULL,
    total_trips INTEGER NOT NULL,
    total_passengers INTEGER NOT NULL,
    avg_passengers_per_trip DOUBLE PRECISION NOT NULL,
    avg_delay_min DOUBLE PRECISION NOT NULL,
    on_time_trips INTEGER NOT NULL,
    delayed_trips INTEGER NOT NULL,
    on_time_pct DOUBLE PRECISION NOT NULL,
    avg_utilization_pct DOUBLE PRECISION NOT NULL,
    performance_tier VARCHAR(24) NOT NULL,
    computed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS gold_hourly_summaries (
    id SERIAL PRIMARY KEY,
    departure_hour INTEGER NOT NULL,
    route_id VARCHAR(32) NOT NULL,
    total_trips INTEGER NOT NULL,
    total_passengers INTEGER NOT NULL,
    avg_passengers_per_trip DOUBLE PRECISION NOT NULL,
    avg_delay_min DOUBLE PRECISION NOT NULL,
    on_time_pct DOUBLE PRECISION NOT NULL,
    computed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_gold_hourly_hour_route UNIQUE (departure_hour, route_id)
);
