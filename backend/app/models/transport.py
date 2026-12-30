"""SQLAlchemy ORM models for TransitFlow's Medallion Architecture."""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UploadedDataset(Base):
    """Stores metadata and raw CSV bytes for uploaded datasets (cloud-safe on Render)."""

    __tablename__ = "uploaded_datasets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    column_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    columns_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    validation_summary_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    is_valid_schema: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="uploaded")
    raw_content: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, index=True
    )

    pipeline_runs: Mapped[list["PipelineRun"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan"
    )


class PipelineRun(Base):
    """Tracks every execution of the Bronze -> Silver -> Gold ETL pipeline."""

    __tablename__ = "pipeline_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    dataset_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("uploaded_datasets.id", ondelete="SET NULL"), nullable=True
    )
    source_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    engine: Mapped[str] = mapped_column(String(32), nullable=False, default="pandas")
    mode: Mapped[str] = mapped_column(String(20), nullable=False, default="replace")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Stage & quality metrics
    records_ingested: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    bronze_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    silver_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    gold_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    invalid_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    missing_values_imputed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, index=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    quality_report_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    dataset: Mapped[UploadedDataset | None] = relationship(back_populates="pipeline_runs")


class BronzeRecord(Base):
    """BRONZE layer: raw ingested transport records preserved as-is for lineage/audit."""

    __tablename__ = "bronze_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    batch_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pipeline_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    source_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    raw_payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    __table_args__ = (Index("ix_bronze_batch_row", "batch_id", "row_number"),)


class SilverRecord(Base):
    """SILVER layer: cleaned, validated, typed, and standardized transport trip records."""

    __tablename__ = "silver_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    batch_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("pipeline_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    trip_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    route_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    route_name: Mapped[str] = mapped_column(String(120), nullable=False)
    route_type: Mapped[str] = mapped_column(String(40), nullable=False, default="Bus")
    origin: Mapped[str] = mapped_column(String(120), nullable=False, default="Origin Stop")
    destination: Mapped[str] = mapped_column(String(120), nullable=False, default="Terminal Stop")
    vehicle_id: Mapped[str] = mapped_column(String(40), nullable=False, default="VEH-00")
    vehicle_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=60)

    service_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    departure_time: Mapped[str] = mapped_column(String(8), nullable=False)
    arrival_time: Mapped[str] = mapped_column(String(8), nullable=False)
    departure_hour: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    peak_period: Mapped[str] = mapped_column(String(24), nullable=False)

    passenger_count: Mapped[int] = mapped_column(Integer, nullable=False)
    scheduled_duration_min: Mapped[int] = mapped_column(Integer, nullable=False)
    actual_duration_min: Mapped[int] = mapped_column(Integer, nullable=False)
    delay_min: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    is_on_time: Mapped[bool] = mapped_column(Boolean, nullable=False, index=True)
    delay_category: Mapped[str] = mapped_column(String(32), nullable=False)
    utilization_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    had_imputation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    data_source: Mapped[str] = mapped_column(String(40), nullable=False, default="UPLOADED_CSV")
    cleaned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    __table_args__ = (
        Index("ix_silver_date_route", "service_date", "route_id"),
    )


class Route(Base):
    """Master dimension table for public transport routes."""

    __tablename__ = "routes"

    route_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    route_name: Mapped[str] = mapped_column(String(120), nullable=False)
    route_type: Mapped[str] = mapped_column(String(40), nullable=False, default="Bus", index=True)
    origin: Mapped[str] = mapped_column(String(120), nullable=False, default="Origin Stop")
    destination: Mapped[str] = mapped_column(String(120), nullable=False, default="Terminal Stop")
    avg_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    scheduled_duration_min: Mapped[int] = mapped_column(Integer, nullable=False, default=35)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    trips: Mapped[list["Trip"]] = relationship(back_populates="route")


class Trip(Base):
    """Serving fact table containing cleaned, deduplicated public transport trips."""

    __tablename__ = "trips"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    route_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("routes.route_id", ondelete="CASCADE"), nullable=False, index=True
    )
    vehicle_id: Mapped[str] = mapped_column(String(40), nullable=False, default="VEH-00")
    vehicle_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=60)

    service_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    departure_time: Mapped[str] = mapped_column(String(8), nullable=False)
    arrival_time: Mapped[str] = mapped_column(String(8), nullable=False)
    departure_hour: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    peak_period: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    is_weekend: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    passenger_count: Mapped[int] = mapped_column(Integer, nullable=False)
    scheduled_duration_min: Mapped[int] = mapped_column(Integer, nullable=False)
    actual_duration_min: Mapped[int] = mapped_column(Integer, nullable=False)
    delay_min: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    is_on_time: Mapped[bool] = mapped_column(Boolean, nullable=False, index=True)
    delay_category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    utilization_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    data_source: Mapped[str] = mapped_column(String(40), nullable=False, default="UPLOADED_CSV")
    batch_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)

    route: Mapped[Route] = relationship(back_populates="trips")

    __table_args__ = (
        UniqueConstraint("trip_id", "service_date", name="uq_trip_service_date"),
        Index("ix_trips_date_route", "service_date", "route_id"),
        Index("ix_trips_delay_route", "route_id", "delay_min"),
    )


class GoldDailySummary(Base):
    """GOLD layer: pre-aggregated daily metrics per route for fast analytics queries."""

    __tablename__ = "gold_daily_summaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    service_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    route_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    route_name: Mapped[str] = mapped_column(String(120), nullable=False)
    route_type: Mapped[str] = mapped_column(String(40), nullable=False)
    total_trips: Mapped[int] = mapped_column(Integer, nullable=False)
    total_passengers: Mapped[int] = mapped_column(Integer, nullable=False)
    avg_passengers_per_trip: Mapped[float] = mapped_column(Float, nullable=False)
    avg_delay_min: Mapped[float] = mapped_column(Float, nullable=False)
    max_delay_min: Mapped[int] = mapped_column(Integer, nullable=False)
    on_time_trips: Mapped[int] = mapped_column(Integer, nullable=False)
    delayed_trips: Mapped[int] = mapped_column(Integer, nullable=False)
    on_time_pct: Mapped[float] = mapped_column(Float, nullable=False)
    avg_utilization_pct: Mapped[float] = mapped_column(Float, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    __table_args__ = (
        UniqueConstraint("service_date", "route_id", name="uq_gold_daily_date_route"),
    )


class GoldRouteSummary(Base):
    """GOLD layer: pre-aggregated overall KPI summary per route."""

    __tablename__ = "gold_route_summaries"

    route_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    route_name: Mapped[str] = mapped_column(String(120), nullable=False)
    route_type: Mapped[str] = mapped_column(String(40), nullable=False)
    origin: Mapped[str] = mapped_column(String(120), nullable=False)
    destination: Mapped[str] = mapped_column(String(120), nullable=False)
    total_trips: Mapped[int] = mapped_column(Integer, nullable=False)
    total_passengers: Mapped[int] = mapped_column(Integer, nullable=False)
    avg_passengers_per_trip: Mapped[float] = mapped_column(Float, nullable=False)
    avg_delay_min: Mapped[float] = mapped_column(Float, nullable=False)
    on_time_trips: Mapped[int] = mapped_column(Integer, nullable=False)
    delayed_trips: Mapped[int] = mapped_column(Integer, nullable=False)
    on_time_pct: Mapped[float] = mapped_column(Float, nullable=False)
    avg_utilization_pct: Mapped[float] = mapped_column(Float, nullable=False)
    performance_tier: Mapped[str] = mapped_column(String(24), nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class GoldHourlySummary(Base):
    """GOLD layer: pre-aggregated ridership and delay metrics by hour of day and route."""

    __tablename__ = "gold_hourly_summaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    departure_hour: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    route_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    total_trips: Mapped[int] = mapped_column(Integer, nullable=False)
    total_passengers: Mapped[int] = mapped_column(Integer, nullable=False)
    avg_passengers_per_trip: Mapped[float] = mapped_column(Float, nullable=False)
    avg_delay_min: Mapped[float] = mapped_column(Float, nullable=False)
    on_time_pct: Mapped[float] = mapped_column(Float, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    __table_args__ = (
        UniqueConstraint("departure_hour", "route_id", name="uq_gold_hourly_hour_route"),
    )
