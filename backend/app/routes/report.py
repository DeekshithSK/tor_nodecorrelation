"""Report generation routes."""
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from pathlib import Path

from app.db.session import get_db
from app.reports.generator import generate_report


router = APIRouter(prefix="/report", tags=["report"])


@router.get("/generate")
async def generate_report_endpoint(
    correlation_id: int = Query(..., alias="id"),
    db: Session = Depends(get_db),
):
    """Generate and download PDF report for a correlation run."""
    try:
        pdf_path = generate_report(db, correlation_id)
        return FileResponse(
            str(pdf_path),
            media_type="application/pdf",
            filename=pdf_path.name,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Report generation failed: {str(e)}")

