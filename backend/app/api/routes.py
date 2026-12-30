"""Routes catalog and detailed route analytics endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, func
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.transport import (
    GoldDailySummary,
    GoldHourlySummary,
    GoldRouteSummary,
    Route,
    Trip,
)
from app.schemas.transport import RouteDetailResponse, RouteListResponse, RouteSummaryItem

router = APIRouter(prefix="/api/routes", tags=["Routes"])


def _to_item(summary: GoldRouteSummary, capacity: int) -> RouteSummaryItem:
    return RouteSummaryItem(
        route_id=summary.route_id,
        route_name=summary.route_name,
        route_type=summary.route_type,
        origin=summary.origin,
        destination=summary.destination,
        avg_capacity=capacity,
        total_trips=summary.total_trips,
        total_passengers=summary.total_passengers,
        avg_passengers_per_trip=summary.avg_passengers_per_trip,
        avg_delay_min=summary.avg_delay_min,
        on_time_trips=summary.on_time_trips,
        delayed_trips=summary.delayed_trips,
        on_time_pct=summary.on_time_pct,
        avg_utilization_pct=summary.avg_utilization_pct,
        performance_tier=summary.performance_tier,
    )


@router.get("", response_model=RouteListResponse)
def list_routes(
    search: str | None = Query(default=None),
    route_type: str | None = Query(default=None),
    performance_tier: str | None = Query(default=None),
    sort_by: str = Query(default="total_passengers"),
    sort_order: str = Query(default="desc"),
    db: Session = Depends(get_db),
) -> RouteListResponse:
    """List all routes with aggregated Gold-layer KPIs, search, and filters."""
    all_types = sorted(
        {r[0] for r in db.query(GoldRouteSummary.route_type).distinct().all() if r[0]}
    )

    q = db.query(GoldRouteSummary)
    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        q = q.filter(
            func.lower(GoldRouteSummary.route_id).like(term)
            | func.lower(GoldRouteSummary.route_name).like(term)
            | func.lower(GoldRouteSummary.origin).like(term)
            | func.lower(GoldRouteSummary.destination).like(term)
        )
    if route_type and route_type.upper() != "ALL":
        q = q.filter(GoldRouteSummary.route_type == route_type)
    if performance_tier and performance_tier.upper() != "ALL":
        q = q.filter(GoldRouteSummary.performance_tier == performance_tier)

    sort_columns = {
        "route_id": GoldRouteSummary.route_id,
        "route_name": GoldRouteSummary.route_name,
        "total_passengers": GoldRouteSummary.total_passengers,
        "total_trips": GoldRouteSummary.total_trips,
        "avg_delay_min": GoldRouteSummary.avg_delay_min,
        "on_time_pct": GoldRouteSummary.on_time_pct,
        "avg_utilization_pct": GoldRouteSummary.avg_utilization_pct,
    }
    col = sort_columns.get(sort_by, GoldRouteSummary.total_passengers)
    q = q.order_by(asc(col) if sort_order.lower() == "asc" else desc(col))

    summaries = q.all()
    capacities = {r.route_id: r.avg_capacity for r in db.query(Route).all()}

    items = [_to_item(s, capacities.get(s.route_id, 60)) for s in summaries]
    return RouteListResponse(total=len(items), route_types=all_types, items=items)


@router.get("/{route_id}", response_model=RouteDetailResponse)
def get_route_detail(route_id: str, db: Session = Depends(get_db)) -> RouteDetailResponse:
    """Return detailed ridership, delay, hourly profile, and recent trips for one route."""
    rid = route_id.upper()
    summary = db.get(GoldRouteSummary, rid)
    if summary is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Route '{route_id}' not found.",
        )
    route_meta = db.get(Route, rid)
    capacity = route_meta.avg_capacity if route_meta else 60

    daily_rows = (
        db.query(GoldDailySummary)
        .filter(GoldDailySummary.route_id == rid)
        .order_by(asc(GoldDailySummary.service_date))
        .all()
    )
    daily_trends = [
        {
            "date": r.service_date.isoformat(),
            "passengers": r.total_passengers,
            "trips": r.total_trips,
            "avg_delay_min": r.avg_delay_min,
            "on_time_pct": r.on_time_pct,
            "utilization_pct": r.avg_utilization_pct,
        }
        for r in daily_rows
    ]

    hourly_rows = (
        db.query(GoldHourlySummary)
        .filter(GoldHourlySummary.route_id == rid)
        .order_by(asc(GoldHourlySummary.departure_hour))
        .all()
    )
    hourly_profile = [
        {
            "hour": r.departure_hour,
            "label": f"{r.departure_hour:02d}:00",
            "passengers": r.total_passengers,
            "trips": r.total_trips,
            "avg_delay_min": r.avg_delay_min,
            "on_time_pct": r.on_time_pct,
        }
        for r in hourly_rows
    ]

    cat_rows = (
        db.query(Trip.delay_category, func.count(Trip.id))
        .filter(Trip.route_id == rid)
        .group_by(Trip.delay_category)
        .all()
    )
    order = ["On Time", "Minor Delay", "Moderate Delay", "Major Delay"]
    cat_map = {cat: int(cnt) for cat, cnt in cat_rows}
    delay_distribution = [{"category": c, "count": cat_map.get(c, 0)} for c in order]

    recent = (
        db.query(Trip)
        .filter(Trip.route_id == rid)
        .order_by(desc(Trip.service_date), desc(Trip.departure_time))
        .limit(12)
        .all()
    )
    recent_trips = [
        {
            "trip_id": t.trip_id,
            "service_date": t.service_date.isoformat(),
            "departure_time": t.departure_time,
            "arrival_time": t.arrival_time,
            "vehicle_id": t.vehicle_id,
            "passenger_count": t.passenger_count,
            "delay_min": t.delay_min,
            "is_on_time": t.is_on_time,
            "delay_category": t.delay_category,
            "utilization_pct": t.utilization_pct,
        }
        for t in recent
    ]

    return RouteDetailResponse(
        route=_to_item(summary, capacity),
        daily_trends=daily_trends,
        hourly_profile=hourly_profile,
        delay_distribution=delay_distribution,
        recent_trips=recent_trips,
    )
