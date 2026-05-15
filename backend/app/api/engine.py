"""
Engine Router
=============
Exposes the MarketingIntelligenceEngine (12-feature intelligence report)
as a REST API.

Endpoints
---------
POST /engine/analyze
    Upload a file → run all 12 features → return the full report JSON.

POST /engine/simulate
    Upload a file + provide a budget → run the budget simulator (f3).

POST /engine/analyze-by-metric
    Pass an existing metric_id → engine reads the file from storage and
    runs the full 12-feature report.  No re-upload needed.
    Used by the Intelligence Dashboard to reuse files from the Dynamic Dashboard.
"""

from __future__ import annotations

import json
import os
import tempfile
import uuid as _uuid
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.ClientMetric import ClientMetric
from app.models.User import User
from app.services.engine import MarketingIntelligenceEngine

router = APIRouter(prefix="/engine", tags=["engine"])

_ALLOWED_EXT     = {".xlsx", ".csv", ".xls"}
_STORAGE_ROOT    = os.getenv("CLOUD_STORAGE_ROOT", "cloud_storage")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _save_temp(file_bytes: bytes, filename: str) -> str:
    """Write bytes to a NamedTemporaryFile and return the path."""
    ext = os.path.splitext(filename)[1].lower()
    if ext not in _ALLOWED_EXT:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported file type '{ext}'. Accepted: {sorted(_ALLOWED_EXT)}",
        )
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=ext)
    tmp.write(file_bytes)
    tmp.flush()
    tmp.close()
    return tmp.name


def _run_engine(tmp_path: str) -> dict:
    """Run the 12-feature engine and return the parsed report dict."""
    engine = MarketingIntelligenceEngine(tmp_path)
    result_json = engine.execute()
    return json.loads(result_json)


def _assert_metric_access(
    db: Session, metric_id: _uuid.UUID, user: User
) -> ClientMetric:
    """Return the ClientMetric if the user has access, else raise 403/404."""
    from app.models.user_client_access import UserClientAccess

    record = db.query(ClientMetric).filter(ClientMetric.id == metric_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Metric file not found")

    # Verify client belongs to user's agency
    from app.models.Client import Client
    client = (
        db.query(Client)
        .filter(
            Client.id == record.client_id,
            Client.agency_id == user.agency_id,
        )
        .first()
    )
    if not client:
        raise HTTPException(status_code=404, detail="Metric file not found")

    # Admins can access any client in their agency
    if user.role == "admin":
        return record

    # Members need explicit access
    access = (
        db.query(UserClientAccess)
        .filter(
            UserClientAccess.user_id == user.id,
            UserClientAccess.client_id == record.client_id,
        )
        .first()
    )
    if not access:
        raise HTTPException(status_code=403, detail="You do not have access to this file")

    return record


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post(
    "/analyze",
    summary="Run the full 12-feature intelligence report on an uploaded file",
    response_class=JSONResponse,
)
async def analyze_file(
    file: UploadFile = File(..., description="Meta-Ads XLSX or CSV export"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """
    Upload a Meta-Ads data file and receive the complete intelligence report.
    Features that cannot compute (missing columns) are silently skipped.
    """
    filename = file.filename or "upload.xlsx"
    content  = await file.read()

    tmp_path = _save_temp(content, filename)
    try:
        report = await run_in_threadpool(_run_engine, tmp_path)  # P1 FIX: off event loop
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Engine error: {exc}",
        )
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    if "error" in report:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=report["error"],
        )
    return report


class AnalyzeByMetricRequest(BaseModel):
    metric_id: _uuid.UUID


@router.post(
    "/analyze-by-metric",
    summary="Run the full 12-feature report on an already-uploaded metric file",
    response_class=JSONResponse,
)
async def analyze_by_metric(  # P1 FIX: now async
    body: AnalyzeByMetricRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """
    Run the intelligence engine on a file that was previously uploaded via
    ``POST /metrics/upload``.

    The file is read directly from cloud storage — no re-upload needed.
    This enables the Intelligence Dashboard to reuse any file that was
    already stored through the Dynamic Dashboard.

    Access control mirrors ``GET /metrics/{metric_id}``:
    - Admins can analyse any client file in their agency.
    - Members need an explicit ``UserClientAccess`` row.
    """
    record    = _assert_metric_access(db, body.metric_id, current_user)
    # DB work is done — connection released back to the pool here.
    full_path = os.path.join(_STORAGE_ROOT, record.file_path)

    if not os.path.exists(full_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The underlying data file could not be found in storage.",
        )

    # P1 FIX: pass the stored file path directly — no wasteful temp-file copy.
    # P2 benefit: _run_engine → load_data() → _cached_dataframe() will serve
    # a cached DataFrame on repeated calls for the same unchanged file.
    try:
        report = await run_in_threadpool(_run_engine, full_path)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Engine error: {exc}",
        )

    if "error" in report:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=report["error"],
        )
    return report


class SimulateByMetricRequest(BaseModel):
    metric_id: _uuid.UUID
    budget: float


@router.post(
    "/simulate",
    summary="Run the budget simulator (f3) for a given metric_id and budget",
    response_class=JSONResponse,
)
async def simulate_budget(
    body: SimulateByMetricRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    """
    Run the budget simulator (f3) on an already-uploaded metric file.
    """
    if body.budget <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Budget must be a positive number.",
        )

    record = _assert_metric_access(db, body.metric_id, current_user)
    full_path = os.path.join(_STORAGE_ROOT, record.file_path)

    if not os.path.exists(full_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The underlying data file could not be found in storage.",
        )

    try:
        engine = MarketingIntelligenceEngine(full_path)
        if not await run_in_threadpool(engine.load_data):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Failed to load the uploaded file. Check the format.",
            )
        await run_in_threadpool(engine.f3_custom_simulator, budget=body.budget)
        result = engine.final_report.get("3_custom_simulator", {})
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Simulator error: {exc}",
        )

    if not result:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Simulator could not run — required columns (campaign, spend, messages) missing.",
        )
    return result
