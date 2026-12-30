"""Pydantic schemas for TransitFlow REST API."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    status: str
    database: str
    database_dialect: str
    version: str
    environment: str
    counts: dict[str, int]
    timestamp: datetime


class DashboardStatsResponse(BaseModel):
    total_passengers: int
    total_trips: int
    total_routes: int
    avg_delay_min: float
    on_time_performance_pct: float
    avg_passengers_per_trip: float
    avg_utilization_pct: float
    on_time_trips: int
    delayed_trips: int
    peak_hour: str | None
    most_delayed_route: dict[str, Any] | None
    busiest_route: dict[str, Any] | None
    date_range: dict[str, str | None]
    is_demo_data: bool
    applied_filters: dict[str, str | None]


class RidershipTrendsResponse(BaseModel):
    granularity: str
    ridership_trend: list[dict[str, Any]]
    route_passengers: list[dict[str, Any]]
    passenger_distribution: list[dict[str, Any]]
    delay_trends: list[dict[str, Any]]
    peak_hours: list[dict[str, Any]]
    vehicle_utilization: list[dict[str, Any]]


class RouteSummaryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    route_id: str
    route_name: str
    route_type: str
    origin: str
    destination: str
    avg_capacity: int
    total_trips: int
    total_passengers: int
    avg_passengers_per_trip: float
    avg_delay_min: float
    on_time_trips: int
    delayed_trips: int
    on_time_pct: float
    avg_utilization_pct: float
    performance_tier: str


class RouteListResponse(BaseModel):
    total: int
    route_types: list[str]
    items: list[RouteSummaryItem]


class RouteDetailResponse(BaseModel):
    route: RouteSummaryItem
    daily_trends: list[dict[str, Any]]
    hourly_profile: list[dict[str, Any]]
    delay_distribution: list[dict[str, Any]]
    recent_trips: list[dict[str, Any]]


class TripItem(BaseModel):
    id: int
    trip_id: str
    route_id: str
    route_name: str
    route_type: str
    vehicle_id: str
    vehicle_capacity: int
    service_date: date
    departure_time: str
    arrival_time: str
    departure_hour: int
    peak_period: str
    passenger_count: int
    scheduled_duration_min: int
    actual_duration_min: int
    delay_min: int
    is_on_time: bool
    delay_category: str
    utilization_pct: float
    data_source: str


class TripListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    items: list[TripItem]


class DelayAnalyticsResponse(BaseModel):
    summary: dict[str, Any]
    most_delayed_routes: list[dict[str, Any]]
    delay_distribution: list[dict[str, Any]]
    daily_delay_trends: list[dict[str, Any]]
    on_time_vs_delayed: list[dict[str, Any]]
    routes_requiring_improvement: list[dict[str, Any]]


class DatasetUploadResponse(BaseModel):
    dataset_id: str
    filename: str
    file_size_bytes: int
    row_count: int
    column_count: int
    columns: list[str]
    column_mapping: dict[str, str]
    missing_required_columns: list[str]
    is_valid_schema: bool
    missing_values_by_column: dict[str, int]
    total_missing_values: int
    estimated_duplicates: int
    estimated_invalid_rows: int
    sample_rows: list[dict[str, Any]]
    created_at: datetime


class PipelineRunRequest(BaseModel):
    dataset_id: str | None = Field(
        default=None,
        description="Uploaded dataset ID to process. If omitted, runs on the sample demo CSV.",
    )
    mode: Literal["replace", "append"] = Field(
        default="replace",
        description="Replace existing data layers or append new records.",
    )
    engine: Literal["pandas"] = Field(
        default="pandas",
        description="In-API execution engine. PySpark runs via backend/app/pipeline/pyspark_etl.py.",
    )


class PipelineRunSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset_id: str | None
    source_filename: str
    engine: str
    mode: str
    status: str
    is_demo_data: bool
    records_ingested: int
    bronze_count: int
    silver_count: int
    gold_count: int
    duplicate_records: int
    invalid_records: int
    missing_values_imputed: int
    duration_ms: int
    started_at: datetime
    completed_at: datetime | None
    error_message: str | None
    quality_report_json: dict[str, Any]


class PipelineStatusResponse(BaseModel):
    current_status: str
    layer_counts: dict[str, int]
    latest_run: PipelineRunSummary | None
    recent_runs: list[PipelineRunSummary]
    uploaded_datasets: list[dict[str, Any]]
    engine_info: dict[str, Any]
    has_demo_data: bool
