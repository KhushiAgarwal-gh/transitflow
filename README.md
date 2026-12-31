# TransitFlow — Smart Public Transport Data Analytics Platform

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Railway-0D9488?style=for-the-badge)](https://transitflow-api-production.up.railway.app/)
[![API Docs](https://img.shields.io/badge/API%20Docs-Swagger-2563EB?style=for-the-badge)](https://transitflow-api-production.up.railway.app/docs)
[![Health Check](https://img.shields.io/badge/Status-Online-16A34A?style=for-the-badge)](https://transitflow-api-production.up.railway.app/api/health)

**Live Public URLs (verified working from any device):**
- **Live App:** https://transitflow-api-production.up.railway.app/
- **Swagger API Docs:** https://transitflow-api-production.up.railway.app/docs
- **Health Check:** https://transitflow-api-production.up.railway.app/api/health

A full-stack, production-ready public transportation analytics platform featuring a **React + Vite + Recharts** enterprise dashboard, a **FastAPI + SQLAlchemy** REST API, **PostgreSQL** storage, and a reusable **Bronze → Silver → Gold Medallion ETL Pipeline** (implemented in both **Pandas** and **PySpark**).

> **Data Transparency Note:** The bundled `data/sample_data.csv` is a clearly labeled **synthetic demo dataset** (`data_source=SYNTHETIC_DEMO`) containing 1,147 rows across 10 routes over 45 days, including intentional duplicates, missing values, and invalid records so you can observe the ETL data-cleaning workflow immediately. Users can upload their own real-world transit CSV datasets at any time via the **Data Pipeline** module.

---

## Key Features

- **Overview Dashboard**: Real-time KPI cards (Total Passengers, Total Trips, Total Routes, Average Delay, On-Time Performance, Avg Passengers/Trip), interactive Daily/Monthly Ridership chart, Route-wise Passenger bar chart, Mode Distribution donut chart, Peak Travel Hours chart, Delay Trends dual-axis chart, and Vehicle Capacity Utilization chart—all driven by live backend date & route filters.
- **Route Analytics**: Search, filter by transit mode and performance tier, sort corridors, compare routes visually, and click any route to inspect its daily trend, hourly load profile, and recent trips.
- **Trip Management**: Server-side paginated, searchable, filterable, and sortable trip records table displaying departure/arrival schedules, passenger counts vs capacity, utilization bars, and delay status badges.
- **Delay Analytics**: Most delayed routes ranking, delay severity histogram, daily delay trends, On-Time vs Delayed split, and automated flagging of routes requiring operational improvement with actionable recommendations.
- **Data Pipeline (Medallion ETL)**: Drag-and-drop CSV upload, automatic column alias detection & schema validation, missing/duplicate/invalid preview, live **Bronze → Silver → Gold** layer record counts, `Replace` / `Append` execution modes, execution history, rejected-record inspector, and sample CSV download.
- **Reports & CSV Exports**: Live previews and one-click downloadable CSV exports for **Route Performance**, **Daily Ridership**, and **Delay Analysis** reports.

---

## Tech Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite, Tailwind CSS, Recharts, React Router v6, Axios, Lucide React |
| **Backend** | Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0, Gunicorn / Uvicorn |
| **Database** | PostgreSQL (production via `DATABASE_URL`; local SQLite zero-config fallback) |
| **Data Engineering** | Pandas, NumPy, PySpark (`local[*]`), Medallion Architecture (Bronze/Silver/Gold) |
| **Testing** | Pytest, FastAPI TestClient (HTTPX) |
| **Deployment** | Vercel (Frontend), Render (Backend + Managed PostgreSQL), Docker |

---

## System Architecture

```mermaid
flowchart LR
    U[User / Analyst] --> FE[React + Vite UI]
    FE -->|REST API /api/*| API[FastAPI Backend]
    API --> ETL[Medallion ETL Engine]
    ETL --> B[(Bronze: Raw JSON)]
    B --> S[(Silver: Cleaned & Validated)]
    S --> G[(Gold: Aggregated Summaries)]
    B & S & G --> DB[(PostgreSQL)]
```

### Bronze / Silver / Gold Layers

| Layer | Table(s) | Responsibility |
|---|---|---|
| **Bronze** | `bronze_records` | Raw ingested CSV payloads stored verbatim with batch ID & row metadata for audit/replay |
| **Silver** | `silver_records`, `trips`, `routes` | Deduplicated, strictly validated, type-standardized records with route-median imputation & derived delay/utilization metrics |
| **Gold** | `gold_daily_summaries`, `gold_route_summaries`, `gold_hourly_summaries` | Pre-aggregated analytics tables powering instant dashboard charts, KPIs, and CSV reports |

For deeper details, see [`docs/architecture.md`](docs/architecture.md) and [`docs/api_documentation.md`](docs/api_documentation.md).

---

## Project Structure

```text
TransitFlow/
├── backend/
│   ├── app/
│   │   ├── api/              # health, dashboard, routes, trips, analytics, pipeline, reports
│   │   ├── database/         # SQLAlchemy session & init_db
│   │   ├── models/           # Medallion ORM models & indexes
│   │   ├── pipeline/         # etl.py (Pandas) & pyspark_etl.py (Apache Spark)
│   │   ├── schemas/          # Pydantic v2 request/response models
│   │   ├── config.py         # Environment config & Postgres URL normalization
│   │   └── main.py           # FastAPI entry point + CORS + Swagger (/docs)
│   ├── migrations/           # 001_initial_schema.sql (PostgreSQL DDL)
│   ├── tests/                # Comprehensive pytest API & ETL test suite
│   ├── Dockerfile
│   ├── .env.example
│   ├── requirements.txt
│   └── requirements-spark.txt
├── frontend/
│   ├── src/
│   │   ├── components/       # Layout, Toast, UI primitives (KpiCard, ChartCard, Badges)
│   │   ├── pages/            # Overview, Routes, Trips, Delays, Pipeline, Reports
│   │   ├── services/         # Axios API client
│   │   └── utils/            # Formatting & filter helpers
│   ├── .env.example
│   ├── vercel.json
│   └── package.json
├── data/
│   └── sample_data.csv       # Synthetic demo dataset (1,147 rows)
├── scripts/
│   ├── generate_sample_data.py
│   └── seed_database.py
├── docs/
│   ├── architecture.md
│   └── api_documentation.md
├── render.yaml               # Render Blueprint (API + PostgreSQL)
└── README.md
```

---

## Local Setup Instructions

### Prerequisites
- **Python 3.11+** (tested on 3.12 / 3.13)
- **Node.js 18+** & **npm**
- **PostgreSQL 14+** (optional for local dev — falls back to local SQLite if `DATABASE_URL` is unset)

### 1. Backend Setup

```bash
cd backend
pip install -r requirements.txt

# Optional: configure PostgreSQL in backend/.env
# cp .env.example .env

# Seed database through the Bronze -> Silver -> Gold ETL pipeline
cd ..
python scripts/seed_database.py

# Start FastAPI server (Swagger docs at http://127.0.0.1:8000/docs)
cd backend
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open **`http://localhost:5173`** in your browser. Vite automatically proxies `/api` requests to `http://127.0.0.1:8000`.

### 3. Running Tests

```bash
pytest backend/tests/test_api.py -v
```

### 4. Running the PySpark Medallion Pipeline (Optional)

The FastAPI backend uses **Pandas** for responsive in-app CSV ingestion. To run the equivalent distributed **PySpark** batch workflow locally (writes partitioned Parquet layers):

```bash
pip install -r backend/requirements-spark.txt
cd backend
python -m app.pipeline.pyspark_etl --input ../data/sample_data.csv --output ../data/spark_lake
```

> **Note:** PySpark executes in local Spark mode (`local[*]`). No live Azure Databricks connection is claimed or required.

---

## Production Deployment (Render + Vercel + PostgreSQL)

### 1. Push to GitHub
```bash
git init
git add .
git commit -m "Initial commit: TransitFlow Smart Public Transport Analytics Platform"
git branch -M main
git remote add origin https://github.com/<YOUR_USERNAME>/<YOUR_REPO>.git
git push -u origin main
```

### 2. Deploy Backend + PostgreSQL on Render
1. In the [Render Dashboard](https://dashboard.render.com), choose **New → Blueprint** and connect your GitHub repository.
2. Render automatically reads `render.yaml` to provision:
   - **`transitflow-db`** (managed PostgreSQL database)
   - **`transitflow-api`** (FastAPI Python web service wired to `DATABASE_URL`, with health check `/api/health`)
3. Set the **`CORS_ORIGINS`** environment variable on `transitflow-api` to your deployed Vercel frontend URL (e.g., `https://your-transitflow.vercel.app`).
4. Verify your live backend:
   - Health check: `https://<your-render-service>.onrender.com/api/health`
   - Swagger UI: `https://<your-render-service>.onrender.com/docs`

### 3. Deploy Frontend on Vercel
1. In the [Vercel Dashboard](https://vercel.com/new), import the same GitHub repository.
2. Set **Root Directory** to `frontend`.
3. Add environment variable:
   - `VITE_API_BASE_URL` = `https://<your-render-service>.onrender.com` (no trailing slash)
4. Click **Deploy**. `frontend/vercel.json` handles SPA client-side routing automatically.

> **Live Deployment Status:** Deployed as a single-container Docker app (React Frontend + FastAPI Backend + Swagger Docs) on Railway:
> - **Live App:** https://transitflow-api-production.up.railway.app/
> - **Swagger Docs:** https://transitflow-api-production.up.railway.app/docs
> - **Health Check:** https://transitflow-api-production.up.railway.app/api/health
>
> Alternative configs (`render.yaml`, `backend/Dockerfile`, `frontend/vercel.json`) are also included for split Render + Vercel deployments.

---

## Key API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Health check & database layer counts |
| `GET` | `/api/dashboard/stats` | Filtered KPI summary metrics |
| `GET` | `/api/dashboard/ridership-trends` | Daily/monthly trends, route volume, peak hours, utilization |
| `GET` | `/api/routes` | Searchable, filterable routes list |
| `GET` | `/api/routes/{route_id}` | Detailed route analytics & recent trips |
| `GET` | `/api/trips` | Paginated, sortable, filterable trips table |
| `GET` | `/api/analytics/delays` | Delay distribution, trends & action list |
| `POST` | `/api/pipeline/upload` | Upload & validate CSV dataset |
| `POST` | `/api/pipeline/run` | Execute Bronze → Silver → Gold ETL |
| `GET` | `/api/pipeline/status` | Live layer counts, latest run & history |
| `GET` | `/api/reports/ridership` | Daily ridership report (JSON / CSV) |
| `GET` | `/api/reports/delays` | Delay report (JSON / CSV) |
| `GET` | `/api/reports/routes` | Route performance report (JSON / CSV) |

---

## Screenshots

Add screenshots of your running application here after deployment:
- `docs/screenshots/overview-dashboard.png` — Overview Dashboard with KPIs and interactive charts
- `docs/screenshots/route-analytics.png` — Route Analytics & Route Detail drawer
- `docs/screenshots/delay-analytics.png` — Delay Analytics & improvement recommendations
- `docs/screenshots/data-pipeline.png` — Medallion ETL Pipeline & CSV upload validation
- `docs/screenshots/reports.png` — Reports & CSV exports
