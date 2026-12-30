"""Health check API endpoint."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import engine, get_db
from app.pipeline.etl import get_layer_counts
from app.schemas.transport import HealthResponse

router = APIRouter(prefix="/api", tags=["Health"])


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Verify API availability, database connectivity, and layer row counts."""
    settings = get_settings()
    try:
        db.execute(text("SELECT 1"))
        counts = get_layer_counts(db)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database health check failed: {exc}",
        ) from exc

    return HealthResponse(
        status="healthy",
        database="connected",
        database_dialect=engine.dialect.name,
        version=settings.app_version,
        environment=settings.environment,
        counts=counts,
        timestamp=datetime.now(timezone.utc),
    )
