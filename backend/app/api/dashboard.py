"""Dashboard overview KPIs and visualization trend endpoints."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import asc, func
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.transport import GoldDailySummary, GoldHourlySummary, Route, Trip
from app.schemas.transport import DashboardStatsResponse, RidershipTrendsResponse

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


def _apply_trip_filters(
    query: Any,
    start_date: date | None,
    end_date: date | None,
    route_id: str | None,
) -> Any:
    if start_date:
        query = query.filter(Trip.service_date >= start_date)
    if end_date:
        query = query.filter(Trip.service_date <= end_date)
    if route_id and route_id.upper() != "ALL":
        query = query.filter(Trip.route_id == route_id.upper())
    return query


@router.get("/stats", response_model=DashboardStatsResponse)
def get_dashboard_stats(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    route_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> DashboardStatsResponse:
    """Return real-time KPI statistics aggregated from the database with optional filters."""
    global_min, global_max = db.query(
        func.min(Trip.service_date), func.max(Trip.service_date)
    ).first() or (None, None)

    filtered_q = _apply_trip_filters(db.query(Trip), start_date, end_date, route_id)

    agg = filtered_q.with_entities(
        func.count(Trip.id),
        func.coalesce(func.sum(Trip.passenger_count), 0),
        func.count(func.distinct(Trip.route_id)),
        func.coalesce(func.avg(Trip.delay_min), 0.0),
        func.coalesce(func.avg(Trip.passenger_count), 0.0),
        func.coalesce(func.avg(Trip.utilization_pct), 0.0),
    ).first()

    total_trips = int(agg[0] or 0)
    total_passengers = int(agg[1] or 0)
    total_routes = int(agg[2] or 0)
    avg_delay = round(float(agg[3] or 0.0), 2)
    avg_pax_per_trip = round(float(agg[4] or 0.0), 1)
    avg_util = round(float(agg[5] or 0.0), 1)

    on_time_trips = filtered_q.filter(Trip.is_on_time.is_(True)).count()
    delayed_trips = total_trips - on_time_trips
    otp = round((on_time_trips / total_trips) * 100.0, 1) if total_trips else 0.0

    # Peak travel hour in filtered scope
    peak_row = (
        filtered_q.with_entities(Trip.departure_hour, func.sum(Trip.passenger_count).label("pax"))
        .group_by(Trip.departure_hour)
        .order_by(func.sum(Trip.passenger_count).desc())
        .first()
    )
    peak_hour_label = f"{int(peak_row[0]):02d}:00" if peak_row else None

    # Busiest & most delayed routes in filtered scope
    routes_map = {r.route_id: r.route_name for r in db.query(Route).all()}
    route_agg = (
        filtered_q.with_entities(
            Trip.route_id,
            func.sum(Trip.passenger_count).label("pax"),
            func.avg(Trip.delay_min).label("avg_delay"),
        )
        .group_by(Trip.route_id)
        .all()
    )

    busiest_route = None
    most_delayed_route = None
    if route_agg:
        top_pax = max(route_agg, key=lambda r: int(r[1] or 0))
        top_delay = max(route_agg, key=lambda r: float(r[2] or 0.0))
        busiest_route = {
            "route_id": top_pax[0],
            "route_name": routes_map.get(top_pax[0], top_pax[0]),
            "total_passengers": int(top_pax[1] or 0),
        }
        most_delayed_route = {
            "route_id": top_delay[0],
            "route_name": routes_map.get(top_delay[0], top_delay[0]),
            "avg_delay_min": round(float(top_delay[2] or 0.0), 2),
        }

    is_demo = (
        db.query(Trip.id).filter(Trip.data_source == "SYNTHETIC_DEMO").first() is not None
    )

    return DashboardStatsResponse(
        total_passengers=total_passengers,
        total_trips=total_trips,
        total_routes=total_routes,
        avg_delay_min=avg_delay,
        on_time_performance_pct=otp,
        avg_passengers_per_trip=avg_pax_per_trip,
        avg_utilization_pct=avg_util,
        on_time_trips=on_time_trips,
        delayed_trips=delayed_trips,
        peak_hour=peak_hour_label,
        most_delayed_route=most_delayed_route,
        busiest_route=busiest_route,
        date_range={
            "min_date": global_min.isoformat() if global_min else None,
            "max_date": global_max.isoformat() if global_max else None,
        },
        is_demo_data=is_demo,
        applied_filters={
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
            "route_id": route_id.upper() if route_id and route_id.upper() != "ALL" else None,
        },
    )


@router.get("/ridership-trends", response_model=RidershipTrendsResponse)
def get_ridership_trends(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    route_id: str | None = Query(default=None),
    granularity: Literal["daily", "monthly"] = Query(default="daily"),
    db: Session = Depends(get_db),
) -> RidershipTrendsResponse:
    """Return all chart series for the Overview Dashboard from Gold/serving tables."""
    # Use GoldDailySummary for fast daily/monthly trends & route aggregates
    gq = db.query(GoldDailySummary)
    if start_date:
        gq = gq.filter(GoldDailySummary.service_date >= start_date)
    if end_date:
        gq = gq.filter(GoldDailySummary.service_date <= end_date)
    if route_id and route_id.upper() != "ALL":
        gq = gq.filter(GoldDailySummary.route_id == route_id.upper())
    gold_rows = gq.order_by(asc(GoldDailySummary.service_date)).all()

    # 1. Ridership & delay trend (daily or monthly)
    period_buckets: dict[str, dict[str, float]] = defaultdict(
        lambda: {"passengers": 0, "trips": 0, "delay_sum": 0.0, "on_time": 0, "util_sum": 0.0}
    )
    route_buckets: dict[str, dict[str, Any]] = {}
    type_buckets: dict[str, int] = defaultdict(int)

    for row in gold_rows:
        period_key = (
            row.service_date.strftime("%Y-%m")
            if granularity == "monthly"
            else row.service_date.isoformat()
        )
        pb = period_buckets[period_key]
        pb["passengers"] += row.total_passengers
        pb["trips"] += row.total_trips
        pb["delay_sum"] += row.avg_delay_min * row.total_trips
        pb["on_time"] += row.on_time_trips
        pb["util_sum"] += row.avg_utilization_pct * row.total_trips

        rb = route_buckets.setdefault(
            row.route_id,
            {
                "route_id": row.route_id,
                "route_name": row.route_name,
                "route_type": row.route_type,
                "total_passengers": 0,
                "total_trips": 0,
                "delay_sum": 0.0,
                "on_time": 0,
                "util_sum": 0.0,
            },
        )
        rb["total_passengers"] += row.total_passengers
        rb["total_trips"] += row.total_trips
        rb["delay_sum"] += row.avg_delay_min * row.total_trips
        rb["on_time"] += row.on_time_trips
        rb["util_sum"] += row.avg_utilization_pct * row.total_trips

        type_buckets[row.route_type] += row.total_passengers

    ridership_trend: list[dict[str, Any]] = []
    delay_trends: list[dict[str, Any]] = []
    for period in sorted(period_buckets.keys()):
        b = period_buckets[period]
        trips = max(int(b["trips"]), 1)
        avg_delay = round(b["delay_sum"] / trips, 2)
        otp = round((b["on_time"] / trips) * 100.0, 1)
        ridership_trend.append(
            {
                "period": period,
                "passengers": int(b["passengers"]),
                "trips": int(b["trips"]),
                "avg_passengers": round(b["passengers"] / trips, 1),
            }
        )
        delay_trends.append(
            {
                "period": period,
                "avg_delay_min": avg_delay,
                "on_time_pct": otp,
                "delayed_trips": int(b["trips"] - b["on_time"]),
            }
        )

    route_passengers = sorted(
        [
            {
                "route_id": rb["route_id"],
                "route_name": rb["route_name"],
                "route_type": rb["route_type"],
                "total_passengers": int(rb["total_passengers"]),
                "total_trips": int(rb["total_trips"]),
                "avg_delay_min": round(rb["delay_sum"] / max(rb["total_trips"], 1), 2),
                "on_time_pct": round((rb["on_time"] / max(rb["total_trips"], 1)) * 100.0, 1),
            }
            for rb in route_buckets.values()
        ],
        key=lambda x: x["total_passengers"],
        reverse=True,
    )

    passenger_distribution = sorted(
        [{"name": rtype, "value": int(pax)} for rtype, pax in type_buckets.items()],
        key=lambda x: x["value"],
        reverse=True,
    )

    vehicle_utilization = sorted(
        [
            {
                "route_id": rb["route_id"],
                "route_name": rb["route_name"],
                "utilization_pct": round(rb["util_sum"] / max(rb["total_trips"], 1), 1),
                "total_trips": int(rb["total_trips"]),
            }
            for rb in route_buckets.values()
        ],
        key=lambda x: x["utilization_pct"],
        reverse=True,
    )

    # 2. Peak travel hours (use Trip table when date-filtered, GoldHourlySummary otherwise)
    if start_date or end_date:
        tq = _apply_trip_filters(db.query(Trip), start_date, end_date, route_id)
        hour_rows = (
            tq.with_entities(
                Trip.departure_hour,
                func.sum(Trip.passenger_count).label("passengers"),
                func.count(Trip.id).label("trips"),
                func.avg(Trip.delay_min).label("avg_delay"),
            )
            .group_by(Trip.departure_hour)
            .order_by(asc(Trip.departure_hour))
            .all()
        )
        peak_hours = [
            {
                "hour": int(h),
                "label": f"{int(h):02d}:00",
                "passengers": int(p or 0),
                "trips": int(t or 0),
                "avg_delay_min": round(float(d or 0.0), 2),
            }
            for h, p, t, d in hour_rows
        ]
    else:
        hq = db.query(GoldHourlySummary)
        if route_id and route_id.upper() != "ALL":
            hq = hq.filter(GoldHourlySummary.route_id == route_id.upper())
        h_rows = hq.all()
        h_buckets: dict[int, dict[str, float]] = defaultdict(
            lambda: {"passengers": 0, "trips": 0, "delay_sum": 0.0}
        )
        for hr in h_rows:
            hb = h_buckets[hr.departure_hour]
            hb["passengers"] += hr.total_passengers
            hb["trips"] += hr.total_trips
            hb["delay_sum"] += hr.avg_delay_min * hr.total_trips
        peak_hours = [
            {
                "hour": h,
                "label": f"{h:02d}:00",
                "passengers": int(h_buckets[h]["passengers"]),
                "trips": int(h_buckets[h]["trips"]),
                "avg_delay_min": round(
                    h_buckets[h]["delay_sum"] / max(h_buckets[h]["trips"], 1), 2
                ),
            }
            for h in sorted(h_buckets.keys())
        ]

    return RidershipTrendsResponse(
        granularity=granularity,
        ridership_trend=ridership_trend,
        route_passengers=route_passengers,
        passenger_distribution=passenger_distribution,
        delay_trends=delay_trends,
        peak_hours=peak_hours,
        vehicle_utilization=vehicle_utilization,
    )
