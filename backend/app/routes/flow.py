"""Flow upload and correlation routes."""
from typing import List, Optional
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db.models import FlowEntry, FlowExit, CorrelationRun, CorrelationResult, TorNode
from app.flows.upload import upload_entry_flow, upload_exit_flow
from app.flows.correlation import run_correlation, load_similarity_matrix
from pydantic import BaseModel, field_serializer
from datetime import datetime


router = APIRouter(prefix="/flow", tags=["flow"])


class FlowUploadResponse(BaseModel):
    """Flow upload response model."""

    id: int
    filename: str
    file_path: str
    file_size: Optional[int]
    uploaded_at: datetime

    @field_serializer('uploaded_at')
    def serialize_uploaded_at(self, value: datetime) -> str:
        """Serialize datetime to ISO format string."""
        return value.isoformat() if value else ""

    class Config:
        from_attributes = True


class CorrelationResultResponse(BaseModel):
    """Correlation result response model."""

    id: int
    entry_node_id: Optional[int]
    exit_node_id: Optional[int]
    ml_similarity: Optional[float]
    timing_score: Optional[float]
    relay_flag_weight: Optional[float]
    guard_bandwidth_weight: Optional[float]
    final_score: Optional[float]
    confidence_explanation: Optional[str]
    path_candidates: List[dict]
    created_at: datetime

    @field_serializer('created_at')
    def serialize_created_at(self, value: datetime) -> str:
        """Serialize datetime to ISO format string."""
        return value.isoformat() if value else ""

    class Config:
        from_attributes = True


class CorrelationRunResponse(BaseModel):
    """Correlation run response model."""

    id: int
    entry_flow_id: int
    exit_flow_id: int
    status: str
    started_at: datetime
    completed_at: Optional[datetime]
    error_message: Optional[str]
    results: List[CorrelationResultResponse]
    ml_similarity_matrix: Optional[List[List[float]]] = None

    @field_serializer('started_at')
    def serialize_started_at(self, value: datetime) -> str:
        """Serialize datetime to ISO format string."""
        return value.isoformat() if value else ""

    @field_serializer('completed_at')
    def serialize_completed_at(self, value: Optional[datetime]) -> Optional[str]:
        """Serialize datetime to ISO format string."""
        return value.isoformat() if value else None

    class Config:
        from_attributes = True


@router.post("/upload-entry", response_model=FlowUploadResponse)
async def upload_entry(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload entry flow file."""
    import logging
    logger = logging.getLogger(__name__)
    
    try:
        logger.info(f"Received upload request for file: {file.filename}")
        flow_entry = await upload_entry_flow(db, file)
        logger.info(f"Successfully uploaded file: {flow_entry.id}")
        return flow_entry
    except Exception as e:
        import traceback
        error_detail = f"Upload failed: {str(e)}"
        logger.error(f"Upload error: {error_detail}")
        logger.error(traceback.format_exc())
        print(f"Upload error: {error_detail}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=error_detail)


@router.post("/upload-exit", response_model=FlowUploadResponse)
async def upload_exit(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload exit flow file."""
    try:
        flow_exit = await upload_exit_flow(db, file)
        return flow_exit
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@router.post("/run-correlation")
async def run_correlation_endpoint(
    entry_flow_id: int = Query(...),
    exit_flow_id: int = Query(...),
    db: Session = Depends(get_db),
):
    """Run correlation analysis between entry and exit flows."""
    from app.routes.websocket import emit_correlation_event

    try:
        await emit_correlation_event("FILES_UPLOADED", {"entry_flow_id": entry_flow_id, "exit_flow_id": exit_flow_id})
        await emit_correlation_event("RUNNING_ML", {})
        
        correlation_run = await run_correlation(db, entry_flow_id, exit_flow_id)
        
        await emit_correlation_event("TIMING_ALIGNMENT_DONE", {})
        await emit_correlation_event("SCORING_DONE", {"correlation_id": correlation_run.id})
        await emit_correlation_event("REPORT_READY", {"correlation_id": correlation_run.id})
        
        return {"correlation_id": correlation_run.id, "status": correlation_run.status}
    except Exception as e:
        await emit_correlation_event("CORRELATION_FAILED", {"error": str(e)})
        raise HTTPException(status_code=500, detail=f"Correlation failed: {str(e)}")


@router.get("/get-results", response_model=CorrelationRunResponse)
async def get_results(
    correlation_id: int = Query(..., alias="id"),
    db: Session = Depends(get_db),
):
    """Get correlation results by ID."""
    import logging
    logger = logging.getLogger(__name__)
    
    try:
        correlation_run = db.query(CorrelationRun).filter(CorrelationRun.id == correlation_id).first()
        if not correlation_run:
            raise HTTPException(status_code=404, detail="Correlation run not found")

        results = (
            db.query(CorrelationResult)
            .filter(CorrelationResult.correlation_run_id == correlation_id)
            .order_by(CorrelationResult.final_score.desc())
            .all()
        )

        correlation_run.results = results
        correlation_run.ml_similarity_matrix = load_similarity_matrix(correlation_id)
        logger.info(f"Returning correlation run {correlation_id} with {len(results)} results")
        return correlation_run
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"Error getting results: {str(e)}")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Failed to get results: {str(e)}")


@router.get("/entry-flows", response_model=List[FlowUploadResponse])
async def list_entry_flows(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    """List all entry flow uploads."""
    flows = db.query(FlowEntry).offset(skip).limit(limit).all()
    return flows


@router.get("/exit-flows", response_model=List[FlowUploadResponse])
async def list_exit_flows(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    """List all exit flow uploads."""
    flows = db.query(FlowExit).offset(skip).limit(limit).all()
    return flows


@router.get("/stats")
async def get_stats(db: Session = Depends(get_db)):
    """Get system statistics."""
    from sqlalchemy import func
    
    node_count = db.query(func.count(TorNode.id)).scalar() or 0
    entry_flows_count = db.query(func.count(FlowEntry.id)).scalar() or 0
    exit_flows_count = db.query(func.count(FlowExit.id)).scalar() or 0
    active_correlations = (
        db.query(func.count(CorrelationRun.id))
        .filter(CorrelationRun.status == "running")
        .scalar() or 0
    )
    
    return {
        "node_count": node_count,
        "entry_flows_count": entry_flows_count,
        "exit_flows_count": exit_flows_count,
        "flows_uploaded": entry_flows_count + exit_flows_count,
        "active_correlations": active_correlations,
    }


@router.get("/correlation-runs", response_model=List[CorrelationRunResponse])
async def list_correlation_runs(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    """List all correlation runs with their results."""
    runs = (
        db.query(CorrelationRun)
        .order_by(CorrelationRun.started_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    
    # Load results for each run
    for run in runs:
        results = (
            db.query(CorrelationResult)
            .filter(CorrelationResult.correlation_run_id == run.id)
            .order_by(CorrelationResult.final_score.desc())
            .all()
        )
        run.results = results
    
    return runs

