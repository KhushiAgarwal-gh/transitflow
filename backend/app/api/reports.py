"""Reporting endpoints returning JSON previews and downloadable CSV files."""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.transport import GoldDailySummary, GoldRouteSummary

router = APIRouter(prefix="/api/reports", tags=["Reports"])


def _csv_response(rows: list[dict[str, Any]], fieldnames: list[str], filename: str) -> StreamingResponse:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/ridership")
def ridership_report(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    route_id: str | None = Query(default=None),
    format: Literal["json", "csv"] = Query(default="json"),
    db: Session = Depends(get_db),
):
    """Generate daily ridership report from Gold summaries (JSON preview or CSV download)."""
    q = db.query(GoldDailySummary)
    if start_date:
        q = q.filter(GoldDailySummary.service_date >= start_date)
    if end_date:
        q = q.filter(GoldDailySummary.service_date <= end_date)
    if route_id and route_id.upper() != "ALL":
        q = q.filter(GoldDailySummary.route_id == route_id.upper())
    records = q.order_by(asc(GoldDailySummary.service_date)).all()

    by_date: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "total_trips": 0,
            "total_passengers": 0,
            "on_time_trips": 0,
            "delayed_trips": 0,
            "delay_sum": 0.0,
            "util_sum": 0.0,
            "routes": set(),
        }
    )
    for r in records:
        dk = r.service_date.isoformat()
        b = by_date[dk]
        b["total_trips"] += r.total_trips
        b["total_passengers"] += r.total_passengers
        b["on_time_trips"] += r.on_time_trips
        b["delayed_trips"] += r.delayed_trips
        b["delay_sum"] += r.avg_delay_min * r.total_trips
        b["util_sum"] += r.avg_utilization_pct * r.total_trips
        b["routes"].add(r.route_id)

    rows = []
    for dk in sorted(by_date.keys()):
        b = by_date[dk]
        trips = max(b["total_trips"], 1)
        rows.append(
            {
                "date": dk,
                "active_routes": len(b["routes"]),
                "total_trips": b["total_trips"],
                "total_passengers": b["total_passengers"],
                "avg_passengers_per_trip": round(b["total_passengers"] / trips, 1),
                "avg_delay_min": round(b["delay_sum"] / trips, 2),
                "on_time_pct": round((b["on_time_trips"] / trips) * 100.0, 1),
                "avg_utilization_pct": round(b["util_sum"] / trips, 1),
            }
        )

    fieldnames = [
        "date",
        "active_routes",
        "total_trips",
        "total_passengers",
        "avg_passengers_per_trip",
        "avg_delay_min",
        "on_time_pct",
        "avg_utilization_pct",
    ]
    if format == "csv":
        return _csv_response(rows, fieldnames, "transitflow_daily_ridership_report.csv")

    return {
        "report_type": "daily_ridership",
        "total_rows": len(rows),
        "totals": {
            "total_trips": sum(r["total_trips"] for r in rows),
            "total_passengers": sum(r["total_passengers"] for r in rows),
            "avg_daily_passengers": round(
                sum(r["total_passengers"] for r in rows) / max(len(rows), 1), 1
            ),
        },
        "columns": fieldnames,
        "rows": rows,
    }


@router.get("/delays")
def delay_report(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    route_id: str | None = Query(default=None),
    format: Literal["json", "csv"] = Query(default="json"),
    db: Session = Depends(get_db),
):
    """Generate delay performance report per route (JSON preview or CSV download)."""
    q = db.query(GoldDailySummary)
    if start_date:
        q = q.filter(GoldDailySummary.service_date >= start_date)
    if end_date:
        q = q.filter(GoldDailySummary.service_date <= end_date)
    if route_id and route_id.upper() != "ALL":
        q = q.filter(GoldDailySummary.route_id == route_id.upper())
    records = q.all()

    by_route: dict[str, dict[str, Any]] = {}
    for r in records:
        b = by_route.setdefault(
            r.route_id,
            {
                "route_id": r.route_id,
                "route_name": r.route_name,
                "route_type": r.route_type,
                "total_trips": 0,
                "on_time_trips": 0,
                "delayed_trips": 0,
                "delay_sum": 0.0,
                "max_delay_min": -999,
            },
        )
        b["total_trips"] += r.total_trips
        b["on_time_trips"] += r.on_time_trips
        b["delayed_trips"] += r.delayed_trips
        b["delay_sum"] += r.avg_delay_min * r.total_trips
        if r.max_delay_min > b["max_delay_min"]:
            b["max_delay_min"] = r.max_delay_min

    rows = []
    for b in by_route.values():
        trips = max(b["total_trips"], 1)
        avg_delay = round(b["delay_sum"] / trips, 2)
        delay_rate = round((b["delayed_trips"] / trips) * 100.0, 1)
        rows.append(
            {
                "route_id": b["route_id"],
                "route_name": b["route_name"],
                "route_type": b["route_type"],
                "total_trips": b["total_trips"],
                "on_time_trips": b["on_time_trips"],
                "delayed_trips": b["delayed_trips"],
                "avg_delay_min": avg_delay,
                "max_delay_min": int(b["max_delay_min"]),
                "delay_rate_pct": delay_rate,
                "on_time_pct": round(100.0 - delay_rate, 1),
                "status": "Action Needed"
                if avg_delay >= 8.5 or delay_rate >= 60.0
                else ("Monitor" if avg_delay >= 5.0 else "Healthy"),
            }
        )
    rows.sort(key=lambda x: x["avg_delay_min"], reverse=True)

    fieldnames = [
        "route_id",
        "route_name",
        "route_type",
        "total_trips",
        "on_time_trips",
        "delayed_trips",
        "avg_delay_min",
        "max_delay_min",
        "delay_rate_pct",
        "on_time_pct",
        "status",
    ]
    if format == "csv":
        return _csv_response(rows, fieldnames, "transitflow_delay_report.csv")

    return {
        "report_type": "delays",
        "total_rows": len(rows),
        "totals": {
            "total_trips": sum(r["total_trips"] for r in rows),
            "total_delayed_trips": sum(r["delayed_trips"] for r in rows),
            "avg_delay_min": round(
                sum(r["avg_delay_min"] for r in rows) / max(len(rows), 1), 2
            ),
        },
        "columns": fieldnames,
        "rows": rows,
    }


@router.get("/routes")
def route_performance_report(
    format: Literal["json", "csv"] = Query(default="json"),
    db: Session = Depends(get_db),
):
    """Generate overall route-wise performance summary report (JSON or CSV)."""
    summaries = (
        db.query(GoldRouteSummary)
        .order_by(desc(GoldRouteSummary.total_passengers))
        .all()
    )
    rows = [
        {
            "route_id": s.route_id,
            "route_name": s.route_name,
            "route_type": s.route_type,
            "origin": s.origin,
            "destination": s.destination,
            "total_trips": s.total_trips,
            "total_passengers": s.total_passengers,
            "avg_passengers_per_trip": s.avg_passengers_per_trip,
            "avg_delay_min": s.avg_delay_min,
            "on_time_pct": s.on_time_pct,
            "avg_utilization_pct": s.avg_utilization_pct,
            "performance_tier": s.performance_tier,
        }
        for s in summaries
    ]
    fieldnames = [
        "route_id",
        "route_name",
        "route_type",
        "origin",
        "destination",
        "total_trips",
        "total_passengers",
        "avg_passengers_per_trip",
        "avg_delay_min",
        "on_time_pct",
        "avg_utilization_pct",
        "performance_tier",
    ]
    if format == "csv":
        return _csv_response(rows, fieldnames, "transitflow_route_performance_report.csv")

    return {
        "report_type": "route_performance",
        "total_rows": len(rows),
        "totals": {
            "total_routes": len(rows),
            "total_trips": sum(r["total_trips"] for r in rows),
            "total_passengers": sum(r["total_passengers"] for r in rows),
        },
        "columns": fieldnames,
        "rows": rows,
    }
