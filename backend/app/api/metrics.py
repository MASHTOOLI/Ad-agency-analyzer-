"""
Metrics Router
==============
Endpoints for uploading Meta-Ads CSV/XLSX files linked to a specific client
and querying the resulting dynamic dashboard (schema, cube, trends).

All endpoints require a verified (authenticated) user.
The user must have access to the target client (via UserClientAccess) unless
they are an agency admin — admins can access every client in their agency.

Cloud storage
-------------
Files are NOT stored in the database.  The router writes the raw bytes to a
configurable cloud storage backend (currently implemented as a local directory
that maps 1-to-1 to a cloud bucket path).  Only the resulting path/URL is
persisted in the `client_metrics` table via the ClientMetric model.

To switch to a real cloud provider (GCS, S3, Supabase …) replace the
`_store_file` helper below — everything else stays the same.
"""

from __future__ import annotations

import os
import uuid as _uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.Client import Client
from app.models.ClientMetric import ClientMetric
from app.models.User import User
from app.models.user_client_access import UserClientAccess
from app.schemas.pydanticschema import (
    ClientMetricResponse,
    CubeQuery,
    TrendQuery,
)
from app.services.dynmaic_Dashboard import DynamicDashboardService

router = APIRouter(prefix="/metrics", tags=["metrics"])

# ---------------------------------------------------------------------------
# Cloud-storage helper
# ---------------------------------------------------------------------------

# Base directory that acts as the cloud storage root.
# Override via the CLOUD_STORAGE_ROOT environment variable in production.
_STORAGE_ROOT = os.getenv("CLOUD_STORAGE_ROOT", "cloud_storage")


def _store_file(content: bytes, filename: str, client_id: str) -> str:
    """
    Persist `content` to cloud storage and return the path/URL.

    Current implementation: writes to a local directory tree that mirrors a
    cloud bucket layout ( <root>/clients/<client_id>/<unique>_<filename> ).

    Replace the body of this function with your real cloud-storage SDK call
    (e.g. google.cloud.storage, boto3, supabase-py …) without changing the
    signature.
    """
    folder = os.path.join(_STORAGE_ROOT, "clients", client_id)
    os.makedirs(folder, exist_ok=True)

    unique_name = f"{_uuid.uuid4().hex}_{filename}"
    local_path = os.path.join(folder, unique_name)

    with open(local_path, "wb") as fh:
        fh.write(content)

    # Return the logical path — in production this would be the GCS/S3 URI
    return f"clients/{client_id}/{unique_name}"


# ---------------------------------------------------------------------------
# Access-control helper
# ---------------------------------------------------------------------------

def _assert_client_access(db: Session, user: User, client_id: _uuid.UUID) -> Client:
    """
    Verify the authenticated user can access `client_id` and return the Client.

    Rules:
      - The client must belong to the user's agency.
      - If the user's role is 'admin', any client in the agency is allowed.
      - Otherwise the user must have an explicit UserClientAccess row.
    """
    client = (
        db.query(Client)
        .filter(Client.id == client_id, Client.agency_id == user.agency_id)
        .first()
    )
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")

    if user.role == "admin":
        return client  # admins have full agency access

    access = (
        db.query(UserClientAccess)
        .filter(
            UserClientAccess.user_id == user.id,
            UserClientAccess.client_id == client_id,
        )
        .first()
    )
    if not access:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this client",
        )
    return client


def _get_metric_record(
    db: Session, metric_id: _uuid.UUID, user: User
) -> ClientMetric:
    """Fetch a ClientMetric and assert the user can access its parent client."""
    record = db.query(ClientMetric).filter(ClientMetric.id == metric_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Metric file not found")
    _assert_client_access(db, user, record.client_id)
    return record


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/upload",
    response_model=ClientMetricResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a Meta-Ads CSV/XLSX file for a client",
)
async def upload_metric_file(
    client_id: _uuid.UUID = Form(..., description="UUID of the client this file belongs to"),
    name: str = Form(..., description="Human-readable label for this upload, e.g. 'Q1 2025 Meta Ads'"),
    file: UploadFile = File(..., description="Meta Ads CSV or XLSX export"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """
    Upload a Meta-Ads data file and associate it with a client.

    - Requires a valid JWT (verified user).
    - The requesting user must have access to `client_id` (or be an admin).
    - The file is stored in cloud storage; only its path is saved to the DB.
    """
    _assert_client_access(db, current_user, client_id)

    # Validate file extension
    filename = file.filename or "upload"
    ext = os.path.splitext(filename)[1].lower()
    if ext not in {".csv", ".xlsx"}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported file type '{ext}'. Only .csv and .xlsx are accepted.",
        )

    content = await file.read()

    # Write to cloud storage (swap this call for your real SDK)
    file_path = _store_file(content, filename, str(client_id))

    # Persist metadata record
    record = ClientMetric(
        client_id=client_id,
        name=name,
        file_path=file_path,
        original_filename=filename,
        uploaded_at=datetime.utcnow(),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    # Serialise datetime manually for the response schema
    return {
        "id": record.id,
        "client_id": record.client_id,
        "name": record.name,
        "original_filename": record.original_filename,
        "file_path": record.file_path,
        "uploaded_at": record.uploaded_at.isoformat(),
    }


@router.get(
    "/client/{client_id}",
    response_model=list[ClientMetricResponse],
    summary="List all uploaded metric files for a client",
)
def list_client_metrics(
    client_id: _uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """Return all metric file records for the given client."""
    _assert_client_access(db, current_user, client_id)

    records = (
        db.query(ClientMetric)
        .filter(ClientMetric.client_id == client_id)
        .order_by(ClientMetric.uploaded_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "client_id": r.client_id,
            "name": r.name,
            "original_filename": r.original_filename,
            "file_path": r.file_path,
            "uploaded_at": r.uploaded_at.isoformat(),
        }
        for r in records
    ]


@router.get(
    "/{metric_id}",
    response_model=ClientMetricResponse,
    summary="Get a single metric file record",
)
def get_metric(
    metric_id: _uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """Retrieve metadata for a specific uploaded file."""
    record = _get_metric_record(db, metric_id, current_user)
    return {
        "id": record.id,
        "client_id": record.client_id,
        "name": record.name,
        "original_filename": record.original_filename,
        "file_path": record.file_path,
        "uploaded_at": record.uploaded_at.isoformat(),
    }


@router.delete(
    "/{metric_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a metric file record",
)
def delete_metric(
    metric_id: _uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """
    Delete the DB record for a metric file.
    Note: this does NOT delete the file from cloud storage.
    Add a cloud-storage deletion call here if needed.
    """
    record = _get_metric_record(db, metric_id, current_user)
    db.delete(record)
    db.commit()


# ---------------------------------------------------------------------------
# Dashboard query endpoints
# ---------------------------------------------------------------------------

def _load_service(record: ClientMetric) -> DynamicDashboardService:
    """
    Instantiate DynamicDashboardService from the stored file path.

    In production: download the bytes from cloud storage first, then use
    DynamicDashboardService.from_bytes(content, record.original_filename).
    Currently reads from the local storage root mirror.
    """
    full_path = os.path.join(_STORAGE_ROOT, record.file_path)
    if not os.path.exists(full_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The underlying data file could not be found in storage.",
        )
    return DynamicDashboardService.from_file_path(full_path)


@router.get(
    "/{metric_id}/download",
    summary="Download the raw file bytes for a metric upload",
)
def download_metric_file(
    metric_id: _uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Return the raw file bytes of the uploaded Meta-Ads file.

    Used by the Intelligence Dashboard to retrieve an already-stored file
    and pass it to the engine analysis endpoint — enabling shared access
    between the Dynamic Dashboard and the Intelligence Dashboard without
    the user needing to re-upload.
    """
    from fastapi.responses import Response as _Response

    record    = _get_metric_record(db, metric_id, current_user)
    full_path = os.path.join(_STORAGE_ROOT, record.file_path)

    if not os.path.exists(full_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The underlying data file could not be found in storage.",
        )

    with open(full_path, "rb") as fh:
        content = fh.read()

    # Determine MIME type from extension
    ext = os.path.splitext(record.original_filename or "")[1].lower()
    media_type = (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        if ext in {".xlsx", ".xls"}
        else "text/csv"
    )

    return _Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{record.original_filename}"'},
    )


@router.get(
    "/{metric_id}/schema",
    summary="Detect dimensions and metrics in the uploaded file",
)
def get_schema(
    metric_id: _uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """
    Automatically detects and categorises all columns as:
    - **dimensions** — categorical columns (campaign name, ad set, etc.)
    - **metrics**    — numeric columns (spend, impressions, clicks, etc.)
    - **dates**      — datetime columns
    """
    record = _get_metric_record(db, metric_id, current_user)
    svc = _load_service(record)
    return svc.get_columns()


@router.get(
    "/{metric_id}/summary",
    summary="High-level summary card for the uploaded file",
)
def get_summary(
    metric_id: _uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """Returns row count and column-type counts — useful for a dashboard header."""
    record = _get_metric_record(db, metric_id, current_user)
    svc = _load_service(record)
    return svc.summary()


@router.post(
    "/{metric_id}/query/cube",
    summary="Run an N-dimensional aggregation query",
)
def query_cube(
    metric_id: _uuid.UUID,
    body: CubeQuery,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """
    Group the data by one or more **dimensions** and sum the chosen **metric**.

    Example body:
    ```json
    {
      "dimensions": ["Campaign name", "Ad Set Name"],
      "metric": "Amount spent (USD)"
    }
    ```
    """
    record = _get_metric_record(db, metric_id, current_user)
    svc = _load_service(record)

    schema = svc.get_schema()
    for dim in body.dimensions:
        if dim not in schema["dimensions"]:
            raise HTTPException(
                status_code=422,
                detail=f"'{dim}' is not a recognised dimension. "
                       f"Available: {schema['dimensions']}",
            )
    if body.metric not in schema["metrics"]:
        raise HTTPException(
            status_code=422,
            detail=f"'{body.metric}' is not a recognised metric. "
                   f"Available: {schema['metrics']}",
        )

    return svc.query_cube(body.dimensions, body.metric)


@router.post(
    "/{metric_id}/query/trends",
    summary="Get monthly time-series trend for a metric, with optional dimension drill-down",
)
def query_trends(
    metric_id: _uuid.UUID,
    body: TrendQuery,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """
    Aggregate the chosen **metric** by month.

    ### Simple total trend (no breakdown)
    ```json
    { "metric": "Impressions" }
    ```
    Returns one row per month — the grand total impressions for that month.

    ### Trend broken down by one or more dimensions
    ```json
    {
      "metric": "Amount spent (USD)",
      "dimensions": ["Campaign name"]
    }
    ```
    Returns one row **per campaign per month** so you can compare how
    individual campaigns evolved over time.

    ```json
    {
      "metric": "Clicks (all)",
      "dimensions": ["Campaign name", "Ad Set Name"]
    }
    ```
    Drills down to campaign + ad-set level per month.

    ### Override the date column (optional)
    ```json
    {
      "metric": "Impressions",
      "date_col": "Report Date"
    }
    ```
    By default the first detected date column is used automatically.
    """
    record = _get_metric_record(db, metric_id, current_user)
    svc = _load_service(record)

    # Validate dimensions against the detected schema
    if body.dimensions:
        schema = svc.get_schema()
        bad = [d for d in body.dimensions if d not in schema["dimensions"]]
        if bad:
            raise HTTPException(
                status_code=422,
                detail=f"Unrecognised dimension(s): {bad}. "
                       f"Available dimensions: {schema['dimensions']}",
            )

    try:
        return svc.query_trends(body.metric, body.date_col, body.dimensions)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

