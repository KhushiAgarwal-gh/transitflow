# TransitFlow REST API Documentation

Interactive OpenAPI / Swagger UI is automatically served by FastAPI at **`/docs`** (ReDoc at **`/redoc`**).

## Endpoints

### Health
- **`GET /api/health`**
  - Verifies database connectivity (`SELECT 1`), dialect (`postgresql` or `sqlite`), and live record counts across Bronze, Silver, Gold, Trips, and Routes.

### Dashboard
- **`GET /api/dashboard/stats`**
  - Query params: `start_date`, `end_date`, `route_id`
  - Returns total passengers, total trips, total routes, average delay, on-time performance %, avg passengers/trip, fleet utilization %, busiest route, most delayed route, peak hour, and demo dataset flag.
- **`GET /api/dashboard/ridership-trends`**
  - Query params: `start_date`, `end_date`, `route_id`, `granularity` (`daily` | `monthly`)
  - Returns `ridership_trend`, `route_passengers`, `passenger_distribution`, `delay_trends`, `peak_hours`, and `vehicle_utilization`.

### Routes
- **`GET /api/routes`**
  - Query params: `search`, `route_type`, `performance_tier`, `sort_by`, `sort_order`
  - Returns filtered list of routes with Gold-layer KPIs and available transit modes.
- **`GET /api/routes/{route_id}`**
  - Returns route summary, daily trends, hourly ridership profile, delay category distribution, and recent trips (`404` if not found).

### Trips
- **`GET /api/trips`**
  - Query params: `search`, `route_id`, `start_date`, `end_date`, `delay_status` (`on_time` | `delayed` | `Minor Delay` | `Moderate Delay` | `Major Delay`), `sort_by`, `sort_order`, `page`, `page_size`
  - Returns paginated trip records with total count and page metadata.

### Analytics
- **`GET /api/analytics/delays`**
  - Query params: `start_date`, `end_date`, `route_id`
  - Returns summary KPIs, most delayed routes, delay distribution histogram, daily delay trends, on-time vs delayed split, and routes flagged as requiring improvement.

### Data Pipeline
- **`POST /api/pipeline/upload`** (`multipart/form-data`, field: `file`)
  - Validates `.csv` extension, size limit (default 25 MB), schema headers (with flexible alias matching), missing values, estimated duplicates, and estimated invalid rows. Stores raw CSV bytes in `uploaded_datasets`.
- **`POST /api/pipeline/run`**
  - Body: `{ "dataset_id": string | null, "mode": "replace" | "append", "engine": "pandas" }`
  - Executes Extract → Bronze → Silver → Gold ETL. Returns `422` for invalid schema or zero valid rows, `404` if `dataset_id` does not exist.
- **`GET /api/pipeline/status`**
  - Returns current pipeline status, live Bronze/Silver/Gold counts, latest run summary, recent run history, uploaded datasets, and engine metadata.
- **`GET /api/pipeline/runs/{run_id}`**
  - Returns detailed metrics and `quality_report_json` for a specific run.
- **`GET /api/pipeline/sample-csv`**
  - Downloads the synthetic demo CSV template.

### Reports
- **`GET /api/reports/ridership`** (`start_date`, `end_date`, `route_id`, `format=json|csv`)
- **`GET /api/reports/delays`** (`start_date`, `end_date`, `route_id`, `format=json|csv`)
- **`GET /api/reports/routes`** (`format=json|csv`)
