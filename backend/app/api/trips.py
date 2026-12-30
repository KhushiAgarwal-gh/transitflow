"""Trip management endpoints with search, filtering, sorting, and pagination."""

from __future__ import annotations

import math
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import asc, desc, func
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.transport import Route, Trip
from app.schemas.transport import TripItem, TripListResponse

router = APIRouter(prefix="/api/trips", tags=["Trips"])


@router.get("", response_model=TripListResponse)
def list_trips(
    search: str | None = Query(default=None),
    route_id: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    delay_status: str | None = Query(
        default=None,
        description="Filter: 'on_time', 'delayed', 'Minor Delay', 'Moderate Delay', 'Major Delay'",
    ),
    sort_by: str = Query(default="service_date"),
    sort_order: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=5, le=100),
    db: Session = Depends(get_db),
) -> TripListResponse:
    """Query individual cleaned trip records with pagination, sorting, and filtering."""
    q = db.query(Trip, Route.route_name, Route.route_type).join(
        Route, Trip.route_id == Route.route_id
    )

    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        q = q.filter(
            func.lower(Trip.trip_id).like(term)
            | func.lower(Trip.route_id).like(term)
            | func.lower(Route.route_name).like(term)
            | func.lower(Trip.vehicle_id).like(term)
        )
    if route_id and route_id.upper() != "ALL":
        q = q.filter(Trip.route_id == route_id.upper())
    if start_date:
        q = q.filter(Trip.service_date >= start_date)
    if end_date:
        q = q.filter(Trip.service_date <= end_date)
    if delay_status and delay_status.upper() != "ALL":
        ds = delay_status.lower()
        if ds == "on_time":
            q = q.filter(Trip.is_on_time.is_(True))
        elif ds == "delayed":
            q = q.filter(Trip.is_on_time.is_(False))
        else:
            q = q.filter(func.lower(Trip.delay_category) == ds)

    total = q.count()
    total_pages = max(1, math.ceil(total / page_size))

    sort_map = {
        "trip_id": Trip.trip_id,
        "route_id": Trip.route_id,
        "service_date": Trip.service_date,
        "departure_time": Trip.departure_time,
        "passenger_count": Trip.passenger_count,
        "scheduled_duration_min": Trip.scheduled_duration_min,
        "actual_duration_min": Trip.actual_duration_min,
        "delay_min": Trip.delay_min,
        "utilization_pct": Trip.utilization_pct,
    }
    sort_col = sort_map.get(sort_by, Trip.service_date)
    order_expr = asc(sort_col) if sort_order.lower() == "asc" else desc(sort_col)
    q = q.order_by(order_expr, desc(Trip.departure_time))

    offset = (page - 1) * page_size
    rows = q.offset(offset).limit(page_size).all()

    items = [
        TripItem(
            id=trip.id,
            trip_id=trip.trip_id,
            route_id=trip.route_id,
            route_name=route_name,
            route_type=route_type,
            vehicle_id=trip.vehicle_id,
            vehicle_capacity=trip.vehicle_capacity,
            service_date=trip.service_date,
            departure_time=trip.departure_time,
            arrival_time=trip.arrival_time,
            departure_hour=trip.departure_hour,
            peak_period=trip.peak_period,
            passenger_count=trip.passenger_count,
            scheduled_duration_min=trip.scheduled_duration_min,
            actual_duration_min=trip.actual_duration_min,
            delay_min=trip.delay_min,
            is_on_time=trip.is_on_time,
            delay_category=trip.delay_category,
            utilization_pct=trip.utilization_pct,
            data_source=trip.data_source,
        )
        for trip, route_name, route_type in rows
    ]

    return TripListResponse(
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        items=items,
    )
