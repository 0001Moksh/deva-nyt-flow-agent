from typing import List, Dict, Any
from fastapi import APIRouter, Depends, Query
from app.core.telemetry import get_recent_traces, get_metrics_summary
from app.core.security import require_admin
from app.api.schemas.common import StandardResponse

router = APIRouter()

@router.get("/traces", response_model=StandardResponse[List[Dict[str, Any]]])
async def get_traces_endpoint(
    limit: int = Query(20, ge=1, le=100),
    admin_user: dict = Depends(require_admin)
):
    """Retrieve recent agent request traces (Admin only)."""
    traces = get_recent_traces(limit)
    return StandardResponse(success=True, data=traces)

@router.get("/metrics", response_model=StandardResponse[Dict[str, Any]])
async def get_metrics_endpoint(admin_user: dict = Depends(require_admin)):
    """Retrieve overall LLM provider usage, token metrics, and estimated costs (Admin only)."""
    metrics = get_metrics_summary()
    return StandardResponse(success=True, data=metrics)
