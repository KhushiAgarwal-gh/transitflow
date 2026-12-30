"""Comprehensive automated test suite for TransitFlow backend API & Medallion ETL."""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Use isolated temporary SQLite database for deterministic test runs
TEST_DB_PATH = BACKEND_DIR / "test_transitflow.db"
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["AUTO_SEED_DEMO"] = "true"
os.environ["SAMPLE_CSV_PATH"] = str(PROJECT_ROOT / "data" / "sample_data.csv")

from app.config import get_settings  # noqa: E402

get_settings.cache_clear()

from app.database.init_db import init_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    init_db(seed_demo_if_empty=True)
    with TestClient(app) as c:
        yield c
    if TEST_DB_PATH.exists():
        try:
            TEST_DB_PATH.unlink()
        except OSError:
            pass


def test_health_endpoint(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "healthy"
    assert body["database"] == "connected"
    assert body["counts"]["bronze"] == 1147
    assert body["counts"]["silver"] == 1117
    assert body["counts"]["trips"] == 1117
    assert body["counts"]["routes"] == 10
    assert body["counts"]["gold"] > 0


def test_dashboard_stats_and_filters(client: TestClient):
    all_res = client.get("/api/dashboard/stats")
    assert all_res.status_code == 200
    all_stats = all_res.json()
    assert all_stats["total_trips"] == 1117
    assert all_stats["total_routes"] == 10
    assert all_stats["total_passengers"] > 0
    assert all_stats["is_demo_data"] is True
    assert 0 <= all_stats["on_time_performance_pct"] <= 100

    route_res = client.get("/api/dashboard/stats?route_id=R-101")
    assert route_res.status_code == 200
    r_stats = route_res.json()
    assert r_stats["total_routes"] == 1
    assert r_stats["total_trips"] < all_stats["total_trips"]
    assert r_stats["total_passengers"] < all_stats["total_passengers"]

    date_res = client.get("/api/dashboard/stats?start_date=2026-12-01&end_date=2026-12-10")
    assert date_res.status_code == 200
    assert date_res.json()["total_trips"] < all_stats["total_trips"]


def test_dashboard_ridership_trends(client: TestClient):
    daily = client.get("/api/dashboard/ridership-trends?granularity=daily")
    assert daily.status_code == 200
    d_body = daily.json()
    assert d_body["granularity"] == "daily"
    assert len(d_body["ridership_trend"]) == 45
    assert len(d_body["route_passengers"]) == 10
    assert len(d_body["passenger_distribution"]) >= 3
    assert len(d_body["peak_hours"]) >= 8
    assert len(d_body["delay_trends"]) == 45
    assert len(d_body["vehicle_utilization"]) == 10

    monthly = client.get("/api/dashboard/ridership-trends?granularity=monthly")
    assert monthly.status_code == 200
    assert len(monthly.json()["ridership_trend"]) == 2  # Nov & Dec 2026


def test_routes_list_and_detail(client: TestClient):
    res = client.get("/api/routes")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 10
    assert len(body["items"]) == 10

    filtered = client.get("/api/routes?route_type=Metro&search=downtown")
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["route_id"] == "R-101"

    detail = client.get("/api/routes/R-101")
    assert detail.status_code == 200
    d_body = detail.json()
    assert d_body["route"]["route_id"] == "R-101"
    assert len(d_body["daily_trends"]) > 0
    assert len(d_body["hourly_profile"]) > 0
    assert len(d_body["recent_trips"]) > 0

    missing = client.get("/api/routes/R-999")
    assert missing.status_code == 404


def test_trips_pagination_sorting_filtering(client: TestClient):
    res = client.get("/api/trips?page=1&page_size=15&sort_by=delay_min&sort_order=desc")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 1117
    assert len(body["items"]) == 15
    delays = [t["delay_min"] for t in body["items"]]
    assert delays == sorted(delays, reverse=True)

    delayed_only = client.get("/api/trips?delay_status=delayed&route_id=R-203")
    assert delayed_only.status_code == 200
    for trip in delayed_only.json()["items"]:
        assert trip["route_id"] == "R-203"
        assert trip["is_on_time"] is False


def test_delay_analytics(client: TestClient):
    res = client.get("/api/analytics/delays")
    assert res.status_code == 200
    body = res.json()
    assert body["summary"]["total_trips"] == 1117
    assert len(body["most_delayed_routes"]) == 10
    assert len(body["delay_distribution"]) == 6
    assert len(body["on_time_vs_delayed"]) == 2
    assert len(body["daily_delay_trends"]) == 45
    assert isinstance(body["routes_requiring_improvement"], list)


def test_reports_json_and_csv(client: TestClient):
    for ep in ["/api/reports/ridership", "/api/reports/delays", "/api/reports/routes"]:
        j_res = client.get(f"{ep}?format=json")
        assert j_res.status_code == 200
        assert j_res.json()["total_rows"] > 0

        c_res = client.get(f"{ep}?format=csv")
        assert c_res.status_code == 200
        assert "text/csv" in c_res.headers["content-type"]
        lines = [line for line in c_res.text.strip().splitlines() if line]
        assert len(lines) > 1


def test_pipeline_upload_validation_and_append_execution(client: TestClient):
    # Reject non-CSV
    bad_ext = client.post(
        "/api/pipeline/upload",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert bad_ext.status_code == 400

    # Upload invalid schema CSV (missing required columns)
    invalid_schema_csv = b"foo,bar\n1,2\n3,4\n"
    inv_res = client.post(
        "/api/pipeline/upload",
        files={"file": ("bad_schema.csv", invalid_schema_csv, "text/csv")},
    )
    assert inv_res.status_code == 201
    assert inv_res.json()["is_valid_schema"] is False
    bad_ds_id = inv_res.json()["dataset_id"]

    # Running pipeline on invalid schema dataset returns 422
    run_bad = client.post(
        "/api/pipeline/run",
        json={"dataset_id": bad_ds_id, "mode": "append", "engine": "pandas"},
    )
    assert run_bad.status_code == 422

    # Upload valid CSV containing 2 clean, 1 duplicate, 1 missing passenger_count, 1 invalid negative pax
    valid_csv = io.BytesIO(
        (
            "trip_id,route_id,route_name,date,departure_time,arrival_time,passenger_count,scheduled_duration,actual_duration,delay\n"
            "TRP-NEW-01,R-101,Downtown Express Metro,2026-12-20,08:00,08:30,120,28,30,2\n"
            "TRP-NEW-01,R-101,Downtown Express Metro,2026-12-20,08:00,08:30,120,28,30,2\n"
            "TRP-NEW-02,R-201,Airport Rapid Shuttle,2026-12-20,10:00,10:50,,44,50,6\n"
            "TRP-NEW-BAD,R-201,Airport Rapid Shuttle,2026-12-20,11:00,11:45,-12,44,45,1\n"
        ).encode("utf-8")
    )
    up_res = client.post(
        "/api/pipeline/upload",
        files={"file": ("new_batch.csv", valid_csv.getvalue(), "text/csv")},
    )
    assert up_res.status_code == 201
    up_body = up_res.json()
    assert up_body["is_valid_schema"] is True
    assert up_body["row_count"] == 4
    assert up_body["estimated_duplicates"] == 1
    assert up_body["total_missing_values"] == 1

    # Execute in append mode
    run_res = client.post(
        "/api/pipeline/run",
        json={"dataset_id": up_body["dataset_id"], "mode": "append", "engine": "pandas"},
    )
    assert run_res.status_code == 200
    run_body = run_res.json()
    assert run_body["status"] == "completed"
    assert run_body["bronze_count"] == 4
    assert run_body["silver_count"] == 2
    assert run_body["duplicate_records"] == 1
    assert run_body["invalid_records"] == 1
    assert run_body["missing_values_imputed"] == 1

    # Verify total trips incremented from 1117 -> 1119
    status_res = client.get("/api/pipeline/status")
    assert status_res.status_code == 200
    assert status_res.json()["layer_counts"]["trips"] == 1119
    assert status_res.json()["current_status"] == "completed"
