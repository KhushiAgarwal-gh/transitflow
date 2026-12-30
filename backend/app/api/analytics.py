"""Delay analytics API endpoint."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import get_db
from app.models.transport import Route, Trip
from app.schemas.transport import DelayAnalyticsResponse

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/delays", response_model=DelayAnalyticsResponse)
def get_delay_analytics(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    route_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> DelayAnalyticsResponse:
    """Compute comprehensive delay metrics, distributions, trends, and route action list."""
    settings = get_settings()
    q = db.query(Trip)
    if start_date:
        q = q.filter(Trip.service_date >= start_date)
    if end_date:
        q = q.filter(Trip.service_date <= end_date)
    if route_id and route_id.upper() != "ALL":
        q = q.filter(Trip.route_id == route_id.upper())

    trips = q.all()
    routes_map = {r.route_id: r for r in db.query(Route).all()}

    if not trips:
        return DelayAnalyticsResponse(
            summary={
                "total_trips": 0,
                "avg_delay_min": 0.0,
                "max_delay_min": 0,
                "on_time_trips": 0,
                "delayed_trips": 0,
                "on_time_pct": 0.0,
                "delayed_pct": 0.0,
                "major_delays": 0,
                "on_time_threshold_min": settings.on_time_threshold_min,
            },
            most_delayed_routes=[],
            delay_distribution=[],
            daily_delay_trends=[],
            on_time_vs_delayed=[],
            routes_requiring_improvement=[],
        )

    total_trips = len(trips)
    on_time_trips = sum(1 for t in trips if t.is_on_time)
    delayed_trips = total_trips - on_time_trips
    avg_delay = round(sum(t.delay_min for t in trips) / total_trips, 2)
    max_delay = max(t.delay_min for t in trips)
    major_delays = sum(1 for t in trips if t.delay_category == "Major Delay")

    # Histogram buckets
    bucket_defs = [
        ("Early / 0 min", lambda d: d <= 0),
        ("1–5 min", lambda d: 1 <= d <= 5),
        ("6–10 min", lambda d: 6 <= d <= 10),
        ("11–15 min", lambda d: 11 <= d <= 15),
        ("16–25 min", lambda d: 16 <= d <= 25),
        ("26+ min", lambda d: d > 25),
    ]
    delay_distribution = []
    for label, pred in bucket_defs:
        cnt = sum(1 for t in trips if pred(t.delay_min))
        delay_distribution.append(
            {
                "bucket": label,
                "count": cnt,
                "pct": round((cnt / total_trips) * 100.0, 1),
            }
        )

    # Daily delay trends
    daily_agg: dict[str, dict[str, float]] = defaultdict(
        lambda: {"trips": 0, "delay_sum": 0.0, "delayed": 0, "max_delay": -999}
    )
    route_agg: dict[str, dict[str, Any]] = {}

    for t in trips:
        dk = t.service_date.isoformat()
        daily_agg[dk]["trips"] += 1
        daily_agg[dk]["delay_sum"] += t.delay_min
        if not t.is_on_time:
            daily_agg[dk]["delayed"] += 1
        if t.delay_min > daily_agg[dk]["max_delay"]:
            daily_agg[dk]["max_delay"] = t.delay_min

        rmeta = routes_map.get(t.route_id)
        ra = route_agg.setdefault(
            t.route_id,
            {
                "route_id": t.route_id,
                "route_name": rmeta.route_name if rmeta else t.route_id,
                "route_type": rmeta.route_type if rmeta else "Bus",
                "trips": 0,
                "delay_sum": 0.0,
                "delayed": 0,
                "major_delays": 0,
                "max_delay": -999,
                "passengers": 0,
            },
        )
        ra["trips"] += 1
        ra["delay_sum"] += t.delay_min
        ra["passengers"] += t.passenger_count
        if not t.is_on_time:
            ra["delayed"] += 1
        if t.delay_category == "Major Delay":
            ra["major_delays"] += 1
        if t.delay_min > ra["max_delay"]:
            ra["max_delay"] = t.delay_min

    daily_delay_trends = [
        {
            "date": dk,
            "avg_delay_min": round(daily_agg[dk]["delay_sum"] / daily_agg[dk]["trips"], 2),
            "max_delay_min": int(daily_agg[dk]["max_delay"]),
            "delayed_trips": int(daily_agg[dk]["delayed"]),
            "total_trips": int(daily_agg[dk]["trips"]),
            "delay_rate_pct": round((daily_agg[dk]["delayed"] / daily_agg[dk]["trips"]) * 100.0, 1),
        }
        for dk in sorted(daily_agg.keys())
    ]

    route_stats = []
    for ra in route_agg.values():
        cnt = ra["trips"]
        r_avg_delay = round(ra["delay_sum"] / cnt, 2)
        delay_rate = round((ra["delayed"] / cnt) * 100.0, 1)
        on_time_rate = round(100.0 - delay_rate, 1)
        route_stats.append(
            {
                "route_id": ra["route_id"],
                "route_name": ra["route_name"],
                "route_type": ra["route_type"],
                "total_trips": cnt,
                "total_passengers": ra["passengers"],
                "avg_delay_min": r_avg_delay,
                "max_delay_min": int(ra["max_delay"]),
                "delayed_trips": ra["delayed"],
                "major_delays": ra["major_delays"],
                "delay_rate_pct": delay_rate,
                "on_time_pct": on_time_rate,
            }
        )

    most_delayed_routes = sorted(
        route_stats, key=lambda x: x["avg_delay_min"], reverse=True
    )

    on_time_vs_delayed = [
        {
            "name": f"On Time (≤ {settings.on_time_threshold_min} min)",
            "value": on_time_trips,
            "pct": round((on_time_trips / total_trips) * 100.0, 1),
        },
        {
            "name": f"Delayed (> {settings.on_time_threshold_min} min)",
            "value": delayed_trips,
            "pct": round((delayed_trips / total_trips) * 100.0, 1),
        },
    ]

    # Identify routes requiring operational improvement
    routes_requiring_improvement = []
    for rs in most_delayed_routes:
        if rs["avg_delay_min"] >= 5.0 or rs["delay_rate_pct"] >= 35.0:
            if rs["avg_delay_min"] >= 8.5 or rs["delay_rate_pct"] >= 60.0:
                severity = "High"
                recommendation = "Review timetable buffer, signal priority, and peak-hour headway spacing."
            else:
                severity = "Medium"
                recommendation = "Monitor rush-hour bottlenecks and evaluate dwell time optimization."
            routes_requiring_improvement.append(
                {
                    **rs,
                    "severity": severity,
                    "recommendation": recommendation,
                }
            )

    return DelayAnalyticsResponse(
        summary={
            "total_trips": total_trips,
            "avg_delay_min": avg_delay,
            "max_delay_min": int(max_delay),
            "on_time_trips": on_time_trips,
            "delayed_trips": delayed_trips,
            "on_time_pct": round((on_time_trips / total_trips) * 100.0, 1),
            "delayed_pct": round((delayed_trips / total_trips) * 100.0, 1),
            "major_delays": major_delays,
            "on_time_threshold_min": settings.on_time_threshold_min,
        },
        most_delayed_routes=most_delayed_routes,
        delay_distribution=delay_distribution,
        daily_delay_trends=daily_delay_trends,
        on_time_vs_delayed=on_time_vs_delayed,
        routes_requiring_improvement=routes_requiring_improvement,
    )
