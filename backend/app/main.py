"""FastAPI application entry point for TransitFlow."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import analytics, dashboard, health, pipeline, reports, routes, trips
from app.config import get_settings
from app.database.init_db import init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("transitflow")

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Initializing TransitFlow API (%s environment)...", settings.environment)
    init_db(seed_demo_if_empty=True)
    yield
    logger.info("TransitFlow API shutting down.")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Production-ready REST API powering TransitFlow – a Smart Public Transport Data "
        "Analytics Platform built with FastAPI, SQLAlchemy, PostgreSQL, Pandas, and PySpark "
        "using a Bronze/Silver/Gold Medallion Architecture."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

allow_origins = settings.cors_origins
allow_credentials = "*" not in allow_origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routers
app.include_router(health.router)
app.include_router(dashboard.router)
app.include_router(routes.router)
app.include_router(trips.router)
app.include_router(analytics.router)
app.include_router(pipeline.router)
app.include_router(reports.router)

# Serve built React SPA when STATIC_DIR is configured (e.g., single-container Docker / Hugging Face Spaces)
_static_dir = settings.static_dir
_index_html = (_static_dir / "index.html") if _static_dir else None
if _static_dir and _index_html and _index_html.is_file():
    _assets_dir = _static_dir / "assets"
    if _assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="assets")

    @app.get("/", include_in_schema=False)
    def serve_spa_root():
        return FileResponse(str(_index_html))

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa_fallback(full_path: str):
        if full_path.startswith(("api/", "docs", "redoc", "openapi.json")):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = (_static_dir / full_path).resolve()
        if (
            candidate.is_file()
            and _static_dir.resolve() in candidate.parents
        ):
            return FileResponse(str(candidate))
        return FileResponse(str(_index_html))
else:
    @app.get("/", tags=["Root"])
    def root() -> dict[str, str]:
        return {
            "service": "TransitFlow API",
            "version": settings.app_version,
            "docs": "/docs",
            "health": "/api/health",
        }
