"""
TransitFlow Reusable Medallion ETL Pipeline (Pandas Engine).

Stages:
  EXTRACT -> Read raw CSV bytes, normalize column headers, validate schema.
  BRONZE  -> Persist raw ingested rows verbatim for lineage & auditability.
  SILVER  -> Deduplicate, validate data integrity, impute recoverable missing
             values, standardize dates/times, compute durations/delays/metrics.
  GOLD    -> Aggregate route, daily, and hourly analytical summary tables.
"""

from __future__ import annotations

import io
import re
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.transport import (
    BronzeRecord,
    GoldDailySummary,
    GoldHourlySummary,
    GoldRouteSummary,
    PipelineRun,
    Route,
    SilverRecord,
    Trip,
    UploadedDataset,
)

# Canonical schema mapped from common CSV header aliases
COLUMN_ALIASES: dict[str, list[str]] = {
    "trip_id": ["trip_id", "trip id", "tripid", "id"],
    "route_id": ["route_id", "route id", "routeid", "line_id", "route_code"],
    "route_name": ["route_name", "route name", "routename", "line_name"],
    "route_type": ["route_type", "route type", "mode", "transit_type", "vehicle_type"],
    "origin": ["origin", "start_stop", "from_stop", "departure_stop", "source"],
    "destination": ["destination", "end_stop", "to_stop", "arrival_stop", "target"],
    "vehicle_id": ["vehicle_id", "vehicle id", "bus_id", "train_id", "fleet_id"],
    "vehicle_capacity": ["vehicle_capacity", "capacity", "seat_capacity", "max_capacity"],
    "date": ["date", "service_date", "trip_date", "travel_date", "day"],
    "departure_time": [
        "departure_time",
        "departure time",
        "dep_time",
        "start_time",
        "scheduled_departure",
    ],
    "arrival_time": [
        "arrival_time",
        "arrival time",
        "arr_time",
        "end_time",
        "actual_arrival",
    ],
    "passenger_count": [
        "passenger_count",
        "passenger count",
        "passengers",
        "ridership",
        "boardings",
        "pax",
    ],
    "scheduled_duration": [
        "scheduled_duration",
        "scheduled duration",
        "scheduled_duration_min",
        "sched_duration",
        "planned_duration",
    ],
    "actual_duration": [
        "actual_duration",
        "actual duration",
        "actual_duration_min",
        "act_duration",
        "trip_duration",
    ],
    "delay": ["delay", "delay_min", "delay_minutes", "trip_delay", "minutes_late"],
    "data_source": ["data_source", "source_type", "dataset_type"],
}

REQUIRED_CANONICAL_COLUMNS = [
    "trip_id",
    "route_id",
    "date",
    "departure_time",
    "passenger_count",
]

TIME_PATTERN = re.compile(r"^\s*(\d{1,2}):(\d{2})(?::(\d{2}))?\s*$")


def _clean_header(name: str) -> str:
    return re.sub(r"[\s\-]+", "_", name.strip().lower()).strip("_")


def detect_column_mapping(columns: list[str]) -> tuple[dict[str, str], list[str]]:
    """Map raw CSV headers to canonical field names and report missing required columns."""
    normalized = {_clean_header(col): col for col in columns}
    raw_lower = {col.strip().lower(): col for col in columns}

    mapping: dict[str, str] = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        matched: str | None = None
        for alias in aliases:
            clean_alias = _clean_header(alias)
            if clean_alias in normalized:
                matched = normalized[clean_alias]
                break
            if alias.strip().lower() in raw_lower:
                matched = raw_lower[alias.strip().lower()]
                break
        if matched is not None:
            mapping[canonical] = matched

    missing_required = [
        req for req in REQUIRED_CANONICAL_COLUMNS if req not in mapping
    ]
    # Ensure at least one delay/duration signal exists or arrival_time exists
    if (
        "arrival_time" not in mapping
        and "actual_duration" not in mapping
        and "delay" not in mapping
    ):
        missing_required.append("arrival_time (or delay/actual_duration)")

    return mapping, missing_required


def _parse_time_str(val: Any) -> tuple[str | None, int | None]:
    """Parse HH:MM or HH:MM:SS strictly into ('HH:MM', hour)."""
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return None, None
    s = str(val).strip()
    if not s or s.lower() in {"nan", "null", "none", "n/a", "-"}:
        return None, None
    match = TIME_PATTERN.match(s)
    if not match:
        return None, None
    hour, minute = int(match.group(1)), int(match.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None, None
    return f"{hour:02d}:{minute:02d}", hour


def _parse_date_val(val: Any) -> date | None:
    """Strictly parse dates without silently inventing values."""
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return None
    s = str(val).strip()
    if not s or s.lower() in {"nan", "null", "none", "n/a"}:
        return None
    parsed = pd.to_datetime(s, errors="coerce", format="mixed")
    if pd.isna(parsed):
        return None
    return parsed.date()


def _parse_optional_number(val: Any) -> tuple[float | None, bool]:
    """Return (number_or_None, was_invalid_non_empty)."""
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return None, False
    s = str(val).strip()
    if not s or s.lower() in {"nan", "null", "none", "n/a", "-"}:
        return None, False
    try:
        num = float(s.replace(",", ""))
        if np.isnan(num) or np.isinf(num):
            return None, True
        return num, False
    except ValueError:
        return None, True


def _add_minutes(service_date: date, hhmm: str, minutes: int) -> str:
    h, m = map(int, hhmm.split(":"))
    dt = datetime(service_date.year, service_date.month, service_date.day, h, m)
    arr = dt + timedelta(minutes=minutes)
    return arr.strftime("%H:%M")


def _duration_between_times(dep_hhmm: str, arr_hhmm: str) -> int:
    dh, dm = map(int, dep_hhmm.split(":"))
    ah, am = map(int, arr_hhmm.split(":"))
    diff = (ah * 60 + am) - (dh * 60 + dm)
    if diff < 0:
        diff += 24 * 60  # overnight crossing
    return diff


def _peak_period(hour: int) -> str:
    if 7 <= hour <= 9:
        return "Morning Peak"
    if 17 <= hour <= 19:
        return "Evening Peak"
    if 10 <= hour <= 16:
        return "Midday"
    if 20 <= hour <= 22:
        return "Late Evening"
    return "Early Morning"


def _delay_category(delay_min: int, threshold: int) -> str:
    if delay_min <= threshold:
        return "On Time"
    if delay_min <= 12:
        return "Minor Delay"
    if delay_min <= 20:
        return "Moderate Delay"
    return "Major Delay"


def _performance_tier(on_time_pct: float, avg_delay: float) -> str:
    if on_time_pct >= 80 and avg_delay <= 4.0:
        return "Excellent"
    if on_time_pct >= 62 and avg_delay <= 6.5:
        return "Good"
    if on_time_pct >= 45 and avg_delay <= 9.5:
        return "Needs Attention"
    return "Critical"


def _infer_route_type(route_id: str, route_name: str) -> str:
    combined = f"{route_id} {route_name}".lower()
    if "metro" in combined or "subway" in combined or route_id.upper().startswith("R-1"):
        return "Metro"
    if "rail" in combined or "tram" in combined or route_id.upper().startswith("R-4"):
        return "Light Rail"
    if "express" in combined or "rapid" in combined or "shuttle" in combined or route_id.upper().startswith("R-2"):
        return "Express Bus"
    return "Local Bus"


def inspect_csv_bytes(raw_bytes: bytes) -> dict[str, Any]:
    """Parse and inspect an uploaded CSV without mutating the database."""
    if not raw_bytes or not raw_bytes.strip():
        raise ValueError("Uploaded CSV file is empty.")

    try:
        df = pd.read_csv(io.BytesIO(raw_bytes), dtype=str, keep_default_na=False)
    except Exception as exc:
        raise ValueError(f"Failed to parse CSV file: {exc}") from exc

    if df.empty and len(df.columns) == 0:
        raise ValueError("Uploaded CSV contains no columns or rows.")

    # Normalize blank whitespace-only cells to empty string for consistent inspection
    df = df.map(lambda v: v.strip() if isinstance(v, str) else str(v))
    columns = list(df.columns)
    mapping, missing_required = detect_column_mapping(columns)

    missing_values_by_column: dict[str, int] = {}
    for col in columns:
        missing_count = int(
            df[col].isin(["", "null", "NULL", "None", "none", "nan", "NaN", "N/A"]).sum()
        )
        if missing_count > 0:
            missing_values_by_column[col] = missing_count

    total_missing = sum(missing_values_by_column.values())

    # Estimate duplicate records using trip_id + date if available, else full row
    if "trip_id" in mapping and "date" in mapping:
        est_dups = int(
            df.duplicated(subset=[mapping["trip_id"], mapping["date"]], keep="first").sum()
        )
    else:
        est_dups = int(df.duplicated(keep="first").sum())

    # Quick validity estimate for upload preview
    est_invalid = 0
    if not missing_required:
        dedup = df.drop_duplicates(
            subset=[mapping["trip_id"], mapping["date"]]
            if ("trip_id" in mapping and "date" in mapping)
            else None,
            keep="first",
        )
        for _, row in dedup.iterrows():
            trip_id = row.get(mapping["trip_id"], "")
            route_id = row.get(mapping["route_id"], "")
            if not trip_id or not route_id:
                est_invalid += 1
                continue
            if _parse_date_val(row.get(mapping["date"], "")) is None:
                est_invalid += 1
                continue
            dep_str, _ = _parse_time_str(row.get(mapping["departure_time"], ""))
            if dep_str is None:
                est_invalid += 1
                continue
            pax, pax_bad = _parse_optional_number(row.get(mapping["passenger_count"], ""))
            if pax_bad or (pax is not None and (pax < 0 or pax > 2000)):
                est_invalid += 1
                continue

    sample_rows = df.head(8).to_dict(orient="records")
    is_demo = False
    if "data_source" in mapping:
        unique_sources = set(df[mapping["data_source"]].str.upper().unique())
        is_demo = "SYNTHETIC_DEMO" in unique_sources

    return {
        "row_count": len(df),
        "column_count": len(columns),
        "columns": columns,
        "column_mapping": mapping,
        "missing_required_columns": missing_required,
        "is_valid_schema": len(missing_required) == 0,
        "missing_values_by_column": missing_values_by_column,
        "total_missing_values": total_missing,
        "estimated_duplicates": est_dups,
        "estimated_invalid_rows": est_invalid,
        "sample_rows": sample_rows,
        "is_demo_data": is_demo,
    }


def _safe_str(val: Any, default: str) -> str:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return default
    s = str(val).strip()
    if not s or s.lower() in {"nan", "null", "none", "n/a"}:
        return default
    return s


def _rebuild_gold_layer(db: Session) -> dict[str, int]:
    """Recompute all GOLD analytical tables directly from the cleaned serving Trips table."""
    db.query(GoldDailySummary).delete()
    db.query(GoldRouteSummary).delete()
    db.query(GoldHourlySummary).delete()
    db.flush()

    routes_map = {r.route_id: r for r in db.query(Route).all()}
    trips = db.query(Trip).all()

    if not trips:
        return {"daily_rows": 0, "route_rows": 0, "hourly_rows": 0, "total_gold": 0}

    df = pd.DataFrame(
        [
            {
                "route_id": t.route_id,
                "route_name": routes_map[t.route_id].route_name
                if t.route_id in routes_map
                else t.route_id,
                "route_type": routes_map[t.route_id].route_type
                if t.route_id in routes_map
                else "Bus",
                "origin": routes_map[t.route_id].origin
                if t.route_id in routes_map
                else "Origin Stop",
                "destination": routes_map[t.route_id].destination
                if t.route_id in routes_map
                else "Terminal Stop",
                "service_date": t.service_date,
                "departure_hour": t.departure_hour,
                "passenger_count": t.passenger_count,
                "delay_min": t.delay_min,
                "is_on_time": int(t.is_on_time),
                "utilization_pct": t.utilization_pct,
            }
            for t in trips
        ]
    )

    now = datetime.now(timezone.utc)

    # 1. Gold Daily Summaries
    daily_grp = (
        df.groupby(["service_date", "route_id", "route_name", "route_type"], as_index=False)
        .agg(
            total_trips=("passenger_count", "count"),
            total_passengers=("passenger_count", "sum"),
            avg_passengers_per_trip=("passenger_count", "mean"),
            avg_delay_min=("delay_min", "mean"),
            max_delay_min=("delay_min", "max"),
            on_time_trips=("is_on_time", "sum"),
            avg_utilization_pct=("utilization_pct", "mean"),
        )
    )

    daily_objs: list[GoldDailySummary] = []
    for row in daily_grp.itertuples(index=False):
        total_trips = int(row.total_trips)
        on_time = int(row.on_time_trips)
        delayed = total_trips - on_time
        on_time_pct = round((on_time / total_trips) * 100.0, 2) if total_trips else 0.0
        daily_objs.append(
            GoldDailySummary(
                service_date=row.service_date,
                route_id=row.route_id,
                route_name=row.route_name,
                route_type=row.route_type,
                total_trips=total_trips,
                total_passengers=int(row.total_passengers),
                avg_passengers_per_trip=round(float(row.avg_passengers_per_trip), 2),
                avg_delay_min=round(float(row.avg_delay_min), 2),
                max_delay_min=int(row.max_delay_min),
                on_time_trips=on_time,
                delayed_trips=delayed,
                on_time_pct=on_time_pct,
                avg_utilization_pct=round(float(row.avg_utilization_pct), 2),
                computed_at=now,
            )
        )
    db.bulk_save_objects(daily_objs)

    # 2. Gold Route Summaries
    route_grp = (
        df.groupby(["route_id", "route_name", "route_type", "origin", "destination"], as_index=False)
        .agg(
            total_trips=("passenger_count", "count"),
            total_passengers=("passenger_count", "sum"),
            avg_passengers_per_trip=("passenger_count", "mean"),
            avg_delay_min=("delay_min", "mean"),
            on_time_trips=("is_on_time", "sum"),
            avg_utilization_pct=("utilization_pct", "mean"),
        )
    )

    route_objs: list[GoldRouteSummary] = []
    for row in route_grp.itertuples(index=False):
        total_trips = int(row.total_trips)
        on_time = int(row.on_time_trips)
        delayed = total_trips - on_time
        on_time_pct = round((on_time / total_trips) * 100.0, 2) if total_trips else 0.0
        avg_delay = round(float(row.avg_delay_min), 2)
        route_objs.append(
            GoldRouteSummary(
                route_id=row.route_id,
                route_name=row.route_name,
                route_type=row.route_type,
                origin=row.origin,
                destination=row.destination,
                total_trips=total_trips,
                total_passengers=int(row.total_passengers),
                avg_passengers_per_trip=round(float(row.avg_passengers_per_trip), 2),
                avg_delay_min=avg_delay,
                on_time_trips=on_time,
                delayed_trips=delayed,
                on_time_pct=on_time_pct,
                avg_utilization_pct=round(float(row.avg_utilization_pct), 2),
                performance_tier=_performance_tier(on_time_pct, avg_delay),
                computed_at=now,
            )
        )
    db.bulk_save_objects(route_objs)

    # 3. Gold Hourly Summaries
    hourly_grp = (
        df.groupby(["departure_hour", "route_id"], as_index=False)
        .agg(
            total_trips=("passenger_count", "count"),
            total_passengers=("passenger_count", "sum"),
            avg_passengers_per_trip=("passenger_count", "mean"),
            avg_delay_min=("delay_min", "mean"),
            on_time_trips=("is_on_time", "sum"),
        )
    )

    hourly_objs: list[GoldHourlySummary] = []
    for row in hourly_grp.itertuples(index=False):
        total_trips = int(row.total_trips)
        on_time_pct = round((int(row.on_time_trips) / total_trips) * 100.0, 2) if total_trips else 0.0
        hourly_objs.append(
            GoldHourlySummary(
                departure_hour=int(row.departure_hour),
                route_id=row.route_id,
                total_trips=total_trips,
                total_passengers=int(row.total_passengers),
                avg_passengers_per_trip=round(float(row.avg_passengers_per_trip), 2),
                avg_delay_min=round(float(row.avg_delay_min), 2),
                on_time_pct=on_time_pct,
                computed_at=now,
            )
        )
    db.bulk_save_objects(hourly_objs)

    db.flush()
    return {
        "daily_rows": len(daily_objs),
        "route_rows": len(route_objs),
        "hourly_rows": len(hourly_objs),
        "total_gold": len(daily_objs) + len(route_objs) + len(hourly_objs),
    }


def run_medallion_pipeline(
    db: Session,
    raw_bytes: bytes,
    source_filename: str,
    mode: str = "replace",
    dataset_id: str | None = None,
    engine_name: str = "pandas",
) -> PipelineRun:
    """Execute the full Bronze -> Silver -> Gold ETL pipeline and record execution metrics."""
    settings = get_settings()
    run_id = str(uuid.uuid4())
    started_at = datetime.now(timezone.utc)
    t0 = time.perf_counter()

    pipeline_run = PipelineRun(
        id=run_id,
        dataset_id=dataset_id,
        source_filename=source_filename,
        engine=engine_name,
        mode=mode,
        status="running",
        started_at=started_at,
        quality_report_json={},
    )
    db.add(pipeline_run)
    db.commit()

    try:
        # ------------------- EXTRACT -------------------
        df = pd.read_csv(io.BytesIO(raw_bytes), dtype=str, keep_default_na=False)
        df = df.map(lambda v: v.strip() if isinstance(v, str) else str(v))
        columns = list(df.columns)
        mapping, missing_required = detect_column_mapping(columns)

        if missing_required:
            raise ValueError(
                f"CSV schema validation failed. Missing required columns: {', '.join(missing_required)}"
            )

        records_ingested = len(df)
        if records_ingested == 0:
            raise ValueError("Uploaded CSV contains header row only (0 records).")

        # Missing value diagnostics before cleaning
        missing_by_col: dict[str, int] = {}
        for col in columns:
            c = int(df[col].isin(["", "null", "NULL", "None", "none", "nan", "NaN", "N/A"]).sum())
            if c > 0:
                missing_by_col[col] = c

        is_demo = False
        if "data_source" in mapping:
            is_demo = "SYNTHETIC_DEMO" in set(df[mapping["data_source"]].str.upper().unique())

        # ------------------- REPLACE MODE CLEANUP -------------------
        if mode == "replace":
            db.query(GoldDailySummary).delete()
            db.query(GoldRouteSummary).delete()
            db.query(GoldHourlySummary).delete()
            db.query(Trip).delete()
            db.query(Route).delete()
            db.query(SilverRecord).delete()
            db.query(BronzeRecord).delete()
            db.flush()

        # ------------------- BRONZE LAYER (RAW) -------------------
        bronze_objs: list[BronzeRecord] = []
        raw_records = df.to_dict(orient="records")
        for idx, rec in enumerate(raw_records, start=1):
            bronze_objs.append(
                BronzeRecord(
                    batch_id=run_id,
                    row_number=idx,
                    source_filename=source_filename,
                    raw_payload=rec,
                    ingested_at=started_at,
                )
            )
        db.bulk_save_objects(bronze_objs)
        bronze_count = len(bronze_objs)
        db.flush()

        # ------------------- SILVER LAYER (CLEAN & VALIDATE) -------------------
        # Compute route-level median passenger counts & durations from valid rows for imputation
        route_pax_samples: dict[str, list[float]] = {}
        route_sched_samples: dict[str, list[float]] = {}
        all_pax_samples: list[float] = []

        for rec in raw_records:
            rid = _safe_str(rec.get(mapping["route_id"]), "")
            if not rid:
                continue
            p_val, p_bad = _parse_optional_number(rec.get(mapping["passenger_count"]))
            if not p_bad and p_val is not None and 0 <= p_val <= 2000:
                route_pax_samples.setdefault(rid, []).append(p_val)
                all_pax_samples.append(p_val)
            if "scheduled_duration" in mapping:
                s_val, s_bad = _parse_optional_number(rec.get(mapping["scheduled_duration"]))
                if not s_bad and s_val is not None and 5 <= s_val <= 300:
                    route_sched_samples.setdefault(rid, []).append(s_val)

        global_median_pax = int(round(float(np.median(all_pax_samples)))) if all_pax_samples else 35

        seen_keys: set[tuple[str, str]] = set()
        if mode == "append":
            existing_keys = db.query(Trip.trip_id, Trip.service_date).all()
            seen_keys = {(t_id, d.isoformat()) for t_id, d in existing_keys}

        duplicate_count = 0
        invalid_count = 0
        missing_imputed_count = 0
        rejection_reasons: dict[str, int] = {}
        rejected_samples: list[dict[str, Any]] = []

        def _reject(row_num: int, rec: dict[str, Any], reason: str) -> None:
            nonlocal invalid_count
            invalid_count += 1
            rejection_reasons[reason] = rejection_reasons.get(reason, 0) + 1
            if len(rejected_samples) < 25:
                rejected_samples.append(
                    {
                        "row_number": row_num,
                        "trip_id": rec.get(mapping["trip_id"], "") or "(blank)",
                        "route_id": rec.get(mapping["route_id"], "") or "(blank)",
                        "date": rec.get(mapping["date"], "") or "(blank)",
                        "reason": reason,
                    }
                )

        silver_objs: list[SilverRecord] = []
        routes_upsert: dict[str, dict[str, Any]] = {}
        trip_objs: list[Trip] = []
        now = datetime.now(timezone.utc)

        for idx, rec in enumerate(raw_records, start=1):
            trip_id = _safe_str(rec.get(mapping["trip_id"]), "")
            route_id = _safe_str(rec.get(mapping["route_id"]), "").upper()

            if not trip_id:
                _reject(idx, rec, "Missing trip_id")
                continue
            if not route_id:
                _reject(idx, rec, "Missing route_id")
                continue

            svc_date = _parse_date_val(rec.get(mapping["date"]))
            if svc_date is None:
                _reject(idx, rec, "Invalid or missing date")
                continue

            # Deduplication on (trip_id, service_date)
            dedup_key = (trip_id, svc_date.isoformat())
            if dedup_key in seen_keys:
                duplicate_count += 1
                continue
            seen_keys.add(dedup_key)

            dep_time, dep_hour = _parse_time_str(rec.get(mapping["departure_time"]))
            if dep_time is None or dep_hour is None:
                _reject(idx, rec, "Invalid or missing departure_time")
                continue

            # Parse optional capacity
            cap_val, cap_bad = (
                _parse_optional_number(rec.get(mapping["vehicle_capacity"]))
                if "vehicle_capacity" in mapping
                else (None, False)
            )
            route_name = _safe_str(
                rec.get(mapping["route_name"]) if "route_name" in mapping else None,
                f"Route {route_id}",
            )
            route_type = _safe_str(
                rec.get(mapping["route_type"]) if "route_type" in mapping else None,
                _infer_route_type(route_id, route_name),
            )
            default_cap = 180 if route_type == "Metro" else (115 if route_type == "Light Rail" else 60)
            vehicle_capacity = int(cap_val) if (not cap_bad and cap_val and cap_val > 0) else default_cap

            # Passenger count validation & median imputation for blank cells
            raw_pax = rec.get(mapping["passenger_count"])
            pax_val, pax_bad = _parse_optional_number(raw_pax)
            had_imputation = False
            if pax_bad:
                _reject(idx, rec, "Non-numeric passenger_count")
                continue
            if pax_val is None:
                # Impute missing passenger count using route median
                r_samples = route_pax_samples.get(route_id)
                pax_int = int(round(float(np.median(r_samples)))) if r_samples else global_median_pax
                missing_imputed_count += 1
                had_imputation = True
            else:
                pax_int = int(round(pax_val))
                if pax_int < 0:
                    _reject(idx, rec, "Negative passenger_count")
                    continue
                if pax_int > vehicle_capacity * 3:
                    _reject(idx, rec, f"Passenger count outlier ({pax_int} vs capacity {vehicle_capacity})")
                    continue

            # Parse arrival_time, scheduled_duration, actual_duration, delay
            arr_time_raw = rec.get(mapping["arrival_time"]) if "arrival_time" in mapping else None
            arr_time, _ = _parse_time_str(arr_time_raw)

            sched_val, sched_bad = (
                _parse_optional_number(rec.get(mapping["scheduled_duration"]))
                if "scheduled_duration" in mapping
                else (None, False)
            )
            act_val, act_bad = (
                _parse_optional_number(rec.get(mapping["actual_duration"]))
                if "actual_duration" in mapping
                else (None, False)
            )
            delay_val, delay_bad = (
                _parse_optional_number(rec.get(mapping["delay"]))
                if "delay" in mapping
                else (None, False)
            )

            if sched_bad or act_bad or delay_bad:
                _reject(idx, rec, "Non-numeric duration or delay field")
                continue
            if sched_val is not None and sched_val <= 0:
                _reject(idx, rec, "Non-positive scheduled_duration")
                continue
            if act_val is not None and act_val <= 0:
                _reject(idx, rec, "Non-positive actual_duration")
                continue

            # Standardize/derive durations & delay
            if sched_val is not None:
                sched_dur = int(round(sched_val))
            elif route_id in route_sched_samples:
                sched_dur = int(round(float(np.median(route_sched_samples[route_id]))))
                missing_imputed_count += 1
                had_imputation = True
            elif arr_time is not None and delay_val is not None:
                sched_dur = max(5, _duration_between_times(dep_time, arr_time) - int(round(delay_val)))
            elif arr_time is not None:
                sched_dur = max(5, _duration_between_times(dep_time, arr_time))
            else:
                sched_dur = 35
                missing_imputed_count += 1
                had_imputation = True

            if act_val is not None:
                act_dur = int(round(act_val))
            elif arr_time is not None:
                act_dur = max(5, _duration_between_times(dep_time, arr_time))
                if "actual_duration" in mapping:
                    missing_imputed_count += 1
                    had_imputation = True
            elif delay_val is not None:
                act_dur = max(5, sched_dur + int(round(delay_val)))
                if "actual_duration" in mapping:
                    missing_imputed_count += 1
                    had_imputation = True
            else:
                act_dur = sched_dur
                missing_imputed_count += 1
                had_imputation = True

            if arr_time is None:
                arr_time = _add_minutes(svc_date, dep_time, act_dur)
                if "arrival_time" in mapping:
                    missing_imputed_count += 1
                    had_imputation = True

            if delay_val is not None:
                delay_min = int(round(delay_val))
            else:
                delay_min = act_dur - sched_dur

            if abs(delay_min) > 240:
                _reject(idx, rec, f"Extreme delay outlier ({delay_min} min)")
                continue

            origin = _safe_str(
                rec.get(mapping["origin"]) if "origin" in mapping else None, "Central Hub"
            )
            destination = _safe_str(
                rec.get(mapping["destination"]) if "destination" in mapping else None,
                "Terminal Station",
            )
            vehicle_id = _safe_str(
                rec.get(mapping["vehicle_id"]) if "vehicle_id" in mapping else None,
                f"VEH-{route_id}",
            )
            data_source = _safe_str(
                rec.get(mapping["data_source"]) if "data_source" in mapping else None,
                "SYNTHETIC_DEMO" if is_demo else "UPLOADED_CSV",
            )

            is_on_time = delay_min <= settings.on_time_threshold_min
            delay_cat = _delay_category(delay_min, settings.on_time_threshold_min)
            peak = _peak_period(dep_hour)
            utilization = round(min(150.0, (pax_int / vehicle_capacity) * 100.0), 2)

            silver_objs.append(
                SilverRecord(
                    batch_id=run_id,
                    trip_id=trip_id,
                    route_id=route_id,
                    route_name=route_name,
                    route_type=route_type,
                    origin=origin,
                    destination=destination,
                    vehicle_id=vehicle_id,
                    vehicle_capacity=vehicle_capacity,
                    service_date=svc_date,
                    departure_time=dep_time,
                    arrival_time=arr_time,
                    departure_hour=dep_hour,
                    peak_period=peak,
                    passenger_count=pax_int,
                    scheduled_duration_min=sched_dur,
                    actual_duration_min=act_dur,
                    delay_min=delay_min,
                    is_on_time=is_on_time,
                    delay_category=delay_cat,
                    utilization_pct=utilization,
                    had_imputation=had_imputation,
                    data_source=data_source,
                    cleaned_at=now,
                )
            )

            if route_id not in routes_upsert:
                routes_upsert[route_id] = {
                    "route_id": route_id,
                    "route_name": route_name,
                    "route_type": route_type,
                    "origin": origin,
                    "destination": destination,
                    "avg_capacity": vehicle_capacity,
                    "scheduled_duration_min": sched_dur,
                }

            trip_objs.append(
                Trip(
                    trip_id=trip_id,
                    route_id=route_id,
                    vehicle_id=vehicle_id,
                    vehicle_capacity=vehicle_capacity,
                    service_date=svc_date,
                    departure_time=dep_time,
                    arrival_time=arr_time,
                    departure_hour=dep_hour,
                    peak_period=peak,
                    is_weekend=svc_date.weekday() >= 5,
                    passenger_count=pax_int,
                    scheduled_duration_min=sched_dur,
                    actual_duration_min=act_dur,
                    delay_min=delay_min,
                    is_on_time=is_on_time,
                    delay_category=delay_cat,
                    utilization_pct=utilization,
                    data_source=data_source,
                    batch_id=run_id,
                )
            )

        if not silver_objs:
            raise ValueError(
                f"No valid records remained after cleaning ({invalid_count} invalid, {duplicate_count} duplicates)."
            )

        # Upsert routes master dimension
        for rid, meta in routes_upsert.items():
            existing_route = db.get(Route, rid)
            if existing_route is None:
                db.add(Route(**meta, is_active=True, updated_at=now))
            else:
                existing_route.route_name = meta["route_name"]
                existing_route.route_type = meta["route_type"]
                existing_route.origin = meta["origin"]
                existing_route.destination = meta["destination"]
                existing_route.avg_capacity = meta["avg_capacity"]
                existing_route.scheduled_duration_min = meta["scheduled_duration_min"]
                existing_route.updated_at = now
        db.flush()

        db.bulk_save_objects(silver_objs)
        db.bulk_save_objects(trip_objs)
        db.flush()

        # ------------------- GOLD LAYER (AGGREGATED ANALYTICS) -------------------
        gold_stats = _rebuild_gold_layer(db)

        duration_ms = int((time.perf_counter() - t0) * 1000)
        completed_at = datetime.now(timezone.utc)

        quality_report = {
            "column_mapping": mapping,
            "missing_values_detected_by_column": missing_by_col,
            "total_missing_cells_detected": sum(missing_by_col.values()),
            "missing_values_imputed": missing_imputed_count,
            "duplicate_records_removed": duplicate_count,
            "invalid_records_rejected": invalid_count,
            "rejection_reasons": rejection_reasons,
            "rejected_samples": rejected_samples,
            "routes_processed": len(routes_upsert),
            "gold_breakdown": gold_stats,
            "pass_rate_pct": round((len(silver_objs) / records_ingested) * 100.0, 2),
        }

        pipeline_run.status = "completed"
        pipeline_run.is_demo_data = is_demo
        pipeline_run.records_ingested = records_ingested
        pipeline_run.bronze_count = bronze_count
        pipeline_run.silver_count = len(silver_objs)
        pipeline_run.gold_count = gold_stats["total_gold"]
        pipeline_run.duplicate_records = duplicate_count
        pipeline_run.invalid_records = invalid_count
        pipeline_run.missing_values_imputed = missing_imputed_count
        pipeline_run.duration_ms = duration_ms
        pipeline_run.completed_at = completed_at
        pipeline_run.quality_report_json = quality_report

        if dataset_id:
            dataset = db.get(UploadedDataset, dataset_id)
            if dataset:
                dataset.status = "processed"

        db.commit()
        db.refresh(pipeline_run)
        return pipeline_run

    except Exception as exc:
        db.rollback()
        duration_ms = int((time.perf_counter() - t0) * 1000)
        failed_run = db.get(PipelineRun, run_id)
        if failed_run is None:
            failed_run = PipelineRun(
                id=run_id,
                dataset_id=dataset_id,
                source_filename=source_filename,
                engine=engine_name,
                mode=mode,
                started_at=started_at,
            )
            db.add(failed_run)
        failed_run.status = "failed"
        failed_run.duration_ms = duration_ms
        failed_run.completed_at = datetime.now(timezone.utc)
        failed_run.error_message = str(exc)
        db.commit()
        db.refresh(failed_run)
        raise


def get_layer_counts(db: Session) -> dict[str, int]:
    """Return current record counts across Bronze, Silver, Gold, and serving layers."""
    bronze = db.query(func.count(BronzeRecord.id)).scalar() or 0
    silver = db.query(func.count(SilverRecord.id)).scalar() or 0
    trips = db.query(func.count(Trip.id)).scalar() or 0
    routes = db.query(func.count(Route.route_id)).scalar() or 0
    gold_daily = db.query(func.count(GoldDailySummary.id)).scalar() or 0
    gold_route = db.query(func.count(GoldRouteSummary.route_id)).scalar() or 0
    gold_hourly = db.query(func.count(GoldHourlySummary.id)).scalar() or 0
    return {
        "bronze": int(bronze),
        "silver": int(silver),
        "gold": int(gold_daily + gold_route + gold_hourly),
        "gold_daily": int(gold_daily),
        "gold_route": int(gold_route),
        "gold_hourly": int(gold_hourly),
        "trips": int(trips),
        "routes": int(routes),
    }
