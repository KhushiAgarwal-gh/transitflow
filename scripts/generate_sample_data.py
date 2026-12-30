"""
Deterministic demo dataset generator for TransitFlow.

IMPORTANT: This generates SYNTHETIC DEMO DATA for analytics testing,
development, and demonstration purposes only. It is NOT real-world
agency data.
"""

from __future__ import annotations

import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

ROUTES = [
    {
        "route_id": "R-101",
        "route_name": "Downtown Express Metro",
        "route_type": "Metro",
        "origin": "Central Station",
        "destination": "Financial District",
        "base_duration": 28,
        "capacity": 180,
        "base_demand": 115,
        "delay_bias": 1.5,
        "delay_spread": 4.0,
        "vehicles": ["M-01", "M-02", "M-03", "M-04"],
    },
    {
        "route_id": "R-102",
        "route_name": "Harbor Crossline Metro",
        "route_type": "Metro",
        "origin": "West Harbor",
        "destination": "East Tech Park",
        "base_duration": 36,
        "capacity": 180,
        "base_demand": 102,
        "delay_bias": 2.2,
        "delay_spread": 5.0,
        "vehicles": ["M-05", "M-06", "M-07", "M-08"],
    },
    {
        "route_id": "R-201",
        "route_name": "Airport Rapid Shuttle",
        "route_type": "Express Bus",
        "origin": "Central Station",
        "destination": "Intl Airport T2",
        "base_duration": 44,
        "capacity": 65,
        "base_demand": 46,
        "delay_bias": 5.5,
        "delay_spread": 9.0,
        "vehicles": ["EB-11", "EB-12", "EB-13"],
    },
    {
        "route_id": "R-202",
        "route_name": "University Corridor Express",
        "route_type": "Express Bus",
        "origin": "North Campus",
        "destination": "Civic Center",
        "base_duration": 32,
        "capacity": 65,
        "base_demand": 49,
        "delay_bias": 4.2,
        "delay_spread": 7.5,
        "vehicles": ["EB-21", "EB-22", "EB-23"],
    },
    {
        "route_id": "R-203",
        "route_name": "Industrial Ring Express",
        "route_type": "Express Bus",
        "origin": "South Depot",
        "destination": "Logistics Hub",
        "base_duration": 50,
        "capacity": 60,
        "base_demand": 34,
        "delay_bias": 8.8,
        "delay_spread": 11.0,
        "vehicles": ["EB-31", "EB-32", "EB-33"],
    },
    {
        "route_id": "R-301",
        "route_name": "Midtown Crosstown Bus",
        "route_type": "Local Bus",
        "origin": "Oakwood Plaza",
        "destination": "Riverfront Mall",
        "base_duration": 42,
        "capacity": 50,
        "base_demand": 31,
        "delay_bias": 6.4,
        "delay_spread": 8.5,
        "vehicles": ["LB-01", "LB-02", "LB-03"],
    },
    {
        "route_id": "R-302",
        "route_name": "Suburban Loop Bus",
        "route_type": "Local Bus",
        "origin": "Greenfield Park",
        "destination": "Maple Heights",
        "base_duration": 48,
        "capacity": 50,
        "base_demand": 26,
        "delay_bias": 7.6,
        "delay_spread": 10.5,
        "vehicles": ["LB-04", "LB-05", "LB-06"],
    },
    {
        "route_id": "R-303",
        "route_name": "Old Town Heritage Loop",
        "route_type": "Local Bus",
        "origin": "Market Square",
        "destination": "Hilltop Museum",
        "base_duration": 35,
        "capacity": 45,
        "base_demand": 24,
        "delay_bias": 3.5,
        "delay_spread": 5.5,
        "vehicles": ["LB-07", "LB-08"],
    },
    {
        "route_id": "R-401",
        "route_name": "Waterfront Light Rail",
        "route_type": "Light Rail",
        "origin": "Pier 9",
        "destination": "Marina Bay",
        "base_duration": 26,
        "capacity": 120,
        "base_demand": 74,
        "delay_bias": 2.0,
        "delay_spread": 4.2,
        "vehicles": ["LR-01", "LR-02", "LR-03"],
    },
    {
        "route_id": "R-402",
        "route_name": "Medical District Tram",
        "route_type": "Light Rail",
        "origin": "Union Hub",
        "destination": "City General Hospital",
        "base_duration": 22,
        "capacity": 110,
        "base_demand": 62,
        "delay_bias": 2.8,
        "delay_spread": 4.8,
        "vehicles": ["LR-04", "LR-05", "LR-06"],
    },
]

DEPARTURE_SLOTS = [
    (6, 10, 0.55),
    (7, 25, 1.15),
    (8, 15, 1.45),
    (9, 10, 1.25),
    (11, 0, 0.72),
    (12, 30, 0.85),
    (14, 15, 0.70),
    (16, 20, 1.05),
    (17, 30, 1.50),
    (18, 25, 1.38),
    (19, 45, 0.88),
    (21, 15, 0.50),
]

FIELDNAMES = [
    "trip_id",
    "route_id",
    "route_name",
    "route_type",
    "origin",
    "destination",
    "vehicle_id",
    "vehicle_capacity",
    "date",
    "departure_time",
    "arrival_time",
    "passenger_count",
    "scheduled_duration",
    "actual_duration",
    "delay",
    "data_source",
]


def generate_dataset(output_path: Path, num_days: int = 45, seed: int = 42) -> dict:
    rng = random.Random(seed)
    end_date = date(2026, 12, 15)
    start_date = end_date - timedelta(days=num_days - 1)

    rows: list[dict] = []
    trip_counter = 10001

    for day_offset in range(num_days):
        current_date = start_date + timedelta(days=day_offset)
        is_weekend = current_date.weekday() >= 5
        # Simulate occasional rainy/disrupted days for realistic delay spikes
        is_weather_event = rng.random() < 0.14
        weather_delay_mult = rng.uniform(1.6, 2.5) if is_weather_event else 1.0
        # Gradual slight ridership growth trend across the window
        trend_factor = 0.94 + 0.14 * (day_offset / max(num_days - 1, 1))

        for route in ROUTES:
            # Sample 2-3 departure slots per route per day (compact yet rich ~1,200 rows)
            daily_trip_count = 2 if is_weekend else rng.choice([2, 3, 3])
            chosen_slots = rng.sample(DEPARTURE_SLOTS, k=daily_trip_count)
            chosen_slots.sort()

            for hour, base_min, demand_mult in chosen_slots:
                dep_minute = (base_min + rng.randint(-8, 12)) % 60
                dep_dt = datetime(
                    current_date.year,
                    current_date.month,
                    current_date.day,
                    hour,
                    dep_minute,
                )
                scheduled_duration = route["base_duration"] + rng.randint(-2, 4)

                # Delay distribution: realistic positive-skewed transit delays
                rush_mult = 1.45 if hour in (7, 8, 9, 17, 18) else 1.0
                if is_weekend:
                    rush_mult *= 0.72

                raw_delay = rng.gauss(route["delay_bias"], route["delay_spread"])
                if raw_delay < 0:
                    delay_min = max(-2, round(raw_delay * 0.4))
                else:
                    delay_min = round(raw_delay * rush_mult * weather_delay_mult)
                # Occasional major incident
                if rng.random() < 0.035:
                    delay_min += rng.randint(14, 34)
                delay_min = max(-3, min(delay_min, 65))

                actual_duration = max(10, scheduled_duration + delay_min)
                arr_dt = dep_dt + timedelta(minutes=actual_duration)

                weekend_demand_mult = 0.68 if is_weekend else 1.0
                # Slightly higher passenger counts on heritage/airport routes on weekends
                if is_weekend and route["route_id"] in ("R-201", "R-303", "R-401"):
                    weekend_demand_mult = 1.08

                expected_pax = (
                    route["base_demand"]
                    * demand_mult
                    * weekend_demand_mult
                    * trend_factor
                )
                passengers = int(round(rng.gauss(expected_pax, expected_pax * 0.16)))
                passengers = max(4, min(passengers, int(route["capacity"] * 1.12)))

                rows.append(
                    {
                        "trip_id": f"TRP-{trip_counter}",
                        "route_id": route["route_id"],
                        "route_name": route["route_name"],
                        "route_type": route["route_type"],
                        "origin": route["origin"],
                        "destination": route["destination"],
                        "vehicle_id": rng.choice(route["vehicles"]),
                        "vehicle_capacity": route["capacity"],
                        "date": current_date.isoformat(),
                        "departure_time": dep_dt.strftime("%H:%M"),
                        "arrival_time": arr_dt.strftime("%H:%M"),
                        "passenger_count": passengers,
                        "scheduled_duration": scheduled_duration,
                        "actual_duration": actual_duration,
                        "delay": delay_min,
                        "data_source": "SYNTHETIC_DEMO",
                    }
                )
                trip_counter += 1

    clean_count = len(rows)

    # Inject a realistic small set of data quality issues so the Bronze -> Silver ETL
    # demonstrably detects duplicates, missing values, and invalid records.
    duplicates_to_add = rng.sample(rows, k=18)
    for dup in duplicates_to_add:
        rows.append(dict(dup))

    # Missing passenger counts / times (14 rows)
    missing_indices = rng.sample(range(clean_count), k=14)
    for i, idx in enumerate(missing_indices):
        if i % 3 == 0:
            rows[idx]["passenger_count"] = ""
        elif i % 3 == 1:
            rows[idx]["arrival_time"] = ""
        else:
            rows[idx]["actual_duration"] = ""

    # Invalid rows that Silver validation should reject (12 rows)
    invalid_records = [
        {
            "trip_id": "TRP-BAD01",
            "route_id": "R-101",
            "route_name": "Downtown Express Metro",
            "route_type": "Metro",
            "origin": "Central Station",
            "destination": "Financial District",
            "vehicle_id": "M-01",
            "vehicle_capacity": 180,
            "date": "2026-12-10",
            "departure_time": "08:30",
            "arrival_time": "09:00",
            "passenger_count": -25,
            "scheduled_duration": 28,
            "actual_duration": 30,
            "delay": 2,
            "data_source": "SYNTHETIC_DEMO",
        },
        {
            "trip_id": "TRP-BAD02",
            "route_id": "R-201",
            "route_name": "Airport Rapid Shuttle",
            "route_type": "Express Bus",
            "origin": "Central Station",
            "destination": "Intl Airport T2",
            "vehicle_id": "EB-11",
            "vehicle_capacity": 65,
            "date": "not-a-date",
            "departure_time": "14:00",
            "arrival_time": "14:48",
            "passenger_count": 42,
            "scheduled_duration": 44,
            "actual_duration": 48,
            "delay": 4,
            "data_source": "SYNTHETIC_DEMO",
        },
        {
            "trip_id": "",
            "route_id": "R-301",
            "route_name": "Midtown Crosstown Bus",
            "route_type": "Local Bus",
            "origin": "Oakwood Plaza",
            "destination": "Riverfront Mall",
            "vehicle_id": "LB-01",
            "vehicle_capacity": 50,
            "date": "2026-12-08",
            "departure_time": "11:15",
            "arrival_time": "12:00",
            "passenger_count": 29,
            "scheduled_duration": 42,
            "actual_duration": 45,
            "delay": 3,
            "data_source": "SYNTHETIC_DEMO",
        },
        {
            "trip_id": "TRP-BAD04",
            "route_id": "",
            "route_name": "Unknown Route",
            "route_type": "Local Bus",
            "origin": "Depot",
            "destination": "Center",
            "vehicle_id": "LB-02",
            "vehicle_capacity": 50,
            "date": "2026-12-05",
            "departure_time": "09:10",
            "arrival_time": "09:50",
            "passenger_count": 18,
            "scheduled_duration": 35,
            "actual_duration": 40,
            "delay": 5,
            "data_source": "SYNTHETIC_DEMO",
        },
        {
            "trip_id": "TRP-BAD05",
            "route_id": "R-102",
            "route_name": "Harbor Crossline Metro",
            "route_type": "Metro",
            "origin": "West Harbor",
            "destination": "East Tech Park",
            "vehicle_id": "M-05",
            "vehicle_capacity": 180,
            "date": "2026-12-09",
            "departure_time": "25:99",
            "arrival_time": "26:40",
            "passenger_count": 90,
            "scheduled_duration": 36,
            "actual_duration": 41,
            "delay": 5,
            "data_source": "SYNTHETIC_DEMO",
        },
        {
            "trip_id": "TRP-BAD06",
            "route_id": "R-302",
            "route_name": "Suburban Loop Bus",
            "route_type": "Local Bus",
            "origin": "Greenfield Park",
            "destination": "Maple Heights",
            "vehicle_id": "LB-04",
            "vehicle_capacity": 50,
            "date": "2026-12-11",
            "departure_time": "16:20",
            "arrival_time": "17:08",
            "passenger_count": "invalid",
            "scheduled_duration": 48,
            "actual_duration": 48,
            "delay": 0,
            "data_source": "SYNTHETIC_DEMO",
        },
        {
            "trip_id": "TRP-BAD07",
            "route_id": "R-203",
            "route_name": "Industrial Ring Express",
            "route_type": "Express Bus",
            "origin": "South Depot",
            "destination": "Logistics Hub",
            "vehicle_id": "EB-31",
            "vehicle_capacity": 60,
            "date": "2026-12-12",
            "departure_time": "07:45",
            "arrival_time": "08:30",
            "passenger_count": 38,
            "scheduled_duration": -15,
            "actual_duration": 45,
            "delay": 60,
            "data_source": "SYNTHETIC_DEMO",
        },
        {
            "trip_id": "TRP-BAD08",
            "route_id": "R-401",
            "route_name": "Waterfront Light Rail",
            "route_type": "Light Rail",
            "origin": "Pier 9",
            "destination": "Marina Bay",
            "vehicle_id": "LR-01",
            "vehicle_capacity": 120,
            "date": "2026-12-03",
            "departure_time": "18:00",
            "arrival_time": "18:28",
            "passenger_count": 950,  # Impossible outlier > 5x capacity
            "scheduled_duration": 26,
            "actual_duration": 28,
            "delay": 2,
            "data_source": "SYNTHETIC_DEMO",
        },
        {
            "trip_id": "TRP-BAD09",
            "route_id": "R-402",
            "route_name": "Medical District Tram",
            "route_type": "Light Rail",
            "origin": "Union Hub",
            "destination": "City General Hospital",
            "vehicle_id": "LR-04",
            "vehicle_capacity": 110,
            "date": "2026-12-02",
            "departure_time": "",
            "arrival_time": "",
            "passenger_count": 55,
            "scheduled_duration": 22,
            "actual_duration": 24,
            "delay": 2,
            "data_source": "SYNTHETIC_DEMO",
        },
        {
            "trip_id": "TRP-BAD10",
            "route_id": "R-303",
            "route_name": "Old Town Heritage Loop",
            "route_type": "Local Bus",
            "origin": "Market Square",
            "destination": "Hilltop Museum",
            "vehicle_id": "LB-07",
            "vehicle_capacity": 45,
            "date": "2026-12-01",
            "departure_time": "12:00",
            "arrival_time": "12:38",
            "passenger_count": -4,
            "scheduled_duration": 35,
            "actual_duration": 38,
            "delay": 3,
            "data_source": "SYNTHETIC_DEMO",
        },
        {
            "trip_id": "TRP-BAD11",
            "route_id": "R-202",
            "route_name": "University Corridor Express",
            "route_type": "Express Bus",
            "origin": "North Campus",
            "destination": "Civic Center",
            "vehicle_id": "EB-21",
            "vehicle_capacity": 65,
            "date": "2026-11-29",
            "departure_time": "08:00",
            "arrival_time": "08:36",
            "passenger_count": 48,
            "scheduled_duration": 0,
            "actual_duration": -10,
            "delay": -10,
            "data_source": "SYNTHETIC_DEMO",
        },
        {
            "trip_id": "TRP-BAD12",
            "route_id": "R-101",
            "route_name": "Downtown Express Metro",
            "route_type": "Metro",
            "origin": "Central Station",
            "destination": "Financial District",
            "vehicle_id": "M-02",
            "vehicle_capacity": 180,
            "date": "2026-13-45",
            "departure_time": "17:15",
            "arrival_time": "17:45",
            "passenger_count": 130,
            "scheduled_duration": 28,
            "actual_duration": 30,
            "delay": 2,
            "data_source": "SYNTHETIC_DEMO",
        },
    ]
    rows.extend(invalid_records)

    rng.shuffle(rows)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)

    return {
        "output_path": str(output_path),
        "total_rows": len(rows),
        "base_clean_rows": clean_count,
        "injected_duplicates": len(duplicates_to_add),
        "injected_missing_fields": len(missing_indices),
        "injected_invalid_rows": len(invalid_records),
        "date_range": f"{start_date.isoformat()} to {end_date.isoformat()}",
        "routes": len(ROUTES),
    }


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent
    summary = generate_dataset(project_root / "data" / "sample_data.csv")
    print("Generated synthetic demo dataset:", summary)
