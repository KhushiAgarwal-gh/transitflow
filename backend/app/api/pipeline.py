"""Data Pipeline API endpoints for CSV upload, validation, ETL execution, and status."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import get_db
from app.models.transport import PipelineRun, Trip, UploadedDataset
from app.pipeline.etl import get_layer_counts, inspect_csv_bytes, run_medallion_pipeline
from app.schemas.transport import (
    DatasetUploadResponse,
    PipelineRunRequest,
    PipelineRunSummary,
    PipelineStatusResponse,
)

router = APIRouter(prefix="/api/pipeline", tags=["Data Pipeline"])


@router.post("/upload", response_model=DatasetUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> DatasetUploadResponse:
    """Upload a CSV transport dataset, validate schema, and preview data quality issues."""
    settings = get_settings()
    filename = Path(file.filename or "upload.csv").name
    if not filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .csv files are supported.",
        )

    raw_bytes = await file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.max_upload_mb} MB.",
        )

    try:
        inspection = inspect_csv_bytes(raw_bytes)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    dataset_id = str(uuid.uuid4())
    dataset = UploadedDataset(
        id=dataset_id,
        filename=filename,
        file_size_bytes=len(raw_bytes),
        row_count=inspection["row_count"],
        column_count=inspection["column_count"],
        columns_json=inspection["columns"],
        validation_summary_json={
            "column_mapping": inspection["column_mapping"],
            "missing_required_columns": inspection["missing_required_columns"],
            "missing_values_by_column": inspection["missing_values_by_column"],
            "total_missing_values": inspection["total_missing_values"],
            "estimated_duplicates": inspection["estimated_duplicates"],
            "estimated_invalid_rows": inspection["estimated_invalid_rows"],
            "sample_rows": inspection["sample_rows"],
        },
        is_valid_schema=inspection["is_valid_schema"],
        is_demo_data=inspection["is_demo_data"],
        status="ready" if inspection["is_valid_schema"] else "invalid_schema",
        raw_content=raw_bytes,
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)

    return DatasetUploadResponse(
        dataset_id=dataset.id,
        filename=dataset.filename,
        file_size_bytes=dataset.file_size_bytes,
        row_count=dataset.row_count,
        column_count=dataset.column_count,
        columns=inspection["columns"],
        column_mapping=inspection["column_mapping"],
        missing_required_columns=inspection["missing_required_columns"],
        is_valid_schema=inspection["is_valid_schema"],
        missing_values_by_column=inspection["missing_values_by_column"],
        total_missing_values=inspection["total_missing_values"],
        estimated_duplicates=inspection["estimated_duplicates"],
        estimated_invalid_rows=inspection["estimated_invalid_rows"],
        sample_rows=inspection["sample_rows"],
        created_at=dataset.created_at,
    )


@router.post("/run", response_model=PipelineRunSummary)
def execute_pipeline(
    payload: PipelineRunRequest,
    db: Session = Depends(get_db),
) -> PipelineRunSummary:
    """Execute the Bronze -> Silver -> Gold ETL pipeline on an uploaded dataset or sample CSV."""
    settings = get_settings()

    if payload.dataset_id:
        dataset = db.get(UploadedDataset, payload.dataset_id)
        if dataset is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Uploaded dataset '{payload.dataset_id}' not found.",
            )
        if not dataset.is_valid_schema:
            missing = dataset.validation_summary_json.get("missing_required_columns", [])
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Dataset schema is invalid. Missing required columns: {', '.join(missing)}",
            )
        if not dataset.raw_content:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Stored CSV content is unavailable for this dataset.",
            )
        raw_bytes = dataset.raw_content
        source_filename = dataset.filename
        dataset_id = dataset.id
    else:
        if not settings.sample_csv_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Default demo dataset (data/sample_data.csv) not found on server.",
            )
        raw_bytes = settings.sample_csv_path.read_bytes()
        source_filename = settings.sample_csv_path.name
        dataset_id = None

    try:
        run = run_medallion_pipeline(
            db=db,
            raw_bytes=raw_bytes,
            source_filename=source_filename,
            mode=payload.mode,
            dataset_id=dataset_id,
            engine_name=payload.engine,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"ETL pipeline execution failed: {exc}",
        ) from exc

    return PipelineRunSummary.model_validate(run)


@router.get("/status", response_model=PipelineStatusResponse)
def get_pipeline_status(db: Session = Depends(get_db)) -> PipelineStatusResponse:
    """Return current Medallion layer counts, latest run status, run history, and uploads."""
    layer_counts = get_layer_counts(db)
    recent_runs = (
        db.query(PipelineRun)
        .order_by(desc(PipelineRun.started_at))
        .limit(15)
        .all()
    )
    latest_run = recent_runs[0] if recent_runs else None

    uploads = (
        db.query(
            UploadedDataset.id,
            UploadedDataset.filename,
            UploadedDataset.file_size_bytes,
            UploadedDataset.row_count,
            UploadedDataset.column_count,
            UploadedDataset.is_valid_schema,
            UploadedDataset.status,
            UploadedDataset.created_at,
        )
        .order_by(desc(UploadedDataset.created_at))
        .limit(12)
        .all()
    )
    uploaded_datasets = [
        {
            "dataset_id": u.id,
            "filename": u.filename,
            "file_size_bytes": u.file_size_bytes,
            "row_count": u.row_count,
            "column_count": u.column_count,
            "is_valid_schema": u.is_valid_schema,
            "status": u.status,
            "created_at": u.created_at.isoformat(),
        }
        for u in uploads
    ]

    has_demo_data = (
        db.query(Trip.id).filter(Trip.data_source == "SYNTHETIC_DEMO").first() is not None
    )

    try:
        import pyspark  # type: ignore[import-not-found]

        pyspark_installed = True
        pyspark_version = getattr(pyspark, "__version__", "installed")
    except ImportError:
        pyspark_installed = False
        pyspark_version = None

    return PipelineStatusResponse(
        current_status=latest_run.status if latest_run else "idle",
        layer_counts=layer_counts,
        latest_run=PipelineRunSummary.model_validate(latest_run) if latest_run else None,
        recent_runs=[PipelineRunSummary.model_validate(r) for r in recent_runs],
        uploaded_datasets=uploaded_datasets,
        engine_info={
            "active_api_engine": "pandas",
            "pyspark_script": "backend/app/pipeline/pyspark_etl.py",
            "pyspark_installed": pyspark_installed,
            "pyspark_version": pyspark_version,
            "databricks_connected": False,
        },
        has_demo_data=has_demo_data,
    )


@router.get("/runs/{run_id}", response_model=PipelineRunSummary)
def get_pipeline_run(run_id: str, db: Session = Depends(get_db)) -> PipelineRunSummary:
    """Retrieve execution log and data quality report for a specific pipeline run."""
    run = db.get(PipelineRun, run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Pipeline run '{run_id}' not found.",
        )
    return PipelineRunSummary.model_validate(run)


@router.get("/sample-csv")
def download_sample_csv() -> FileResponse:
    """Download the synthetic demo CSV template for testing uploads."""
    settings = get_settings()
    if not settings.sample_csv_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sample CSV file not found.",
        )
    return FileResponse(
        path=str(settings.sample_csv_path),
        media_type="text/csv",
        filename="transitflow_sample_demo.csv",
    )
