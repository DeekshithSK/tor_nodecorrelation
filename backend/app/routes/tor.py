"""Tor network routes."""
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.db.session import get_db
from app.db.models import TorNode
from pydantic import BaseModel, field_serializer


router = APIRouter(prefix="/tor", tags=["tor"])


class TorNodeResponse(BaseModel):
    """Tor node response model."""

    id: int
    fingerprint: str
    nickname: Optional[str]
    ip_address: Optional[str]
    country: Optional[str]
    flags: Optional[str]
    is_guard: bool
    is_exit: bool
    is_middle: bool
    bandwidth: Optional[int]
    uptime: Optional[int]
    exit_policy: Optional[str]
    last_seen: Optional[datetime]

    @field_serializer('last_seen')
    def serialize_last_seen(self, value: Optional[datetime]) -> Optional[str]:
        """Serialize datetime to ISO format string."""
        return value.isoformat() if value else None

    class Config:
        from_attributes = True


class PathSuggestion(BaseModel):
    """Tor path suggestion model."""

    guard: TorNodeResponse
    middle: TorNodeResponse
    exit: TorNodeResponse
    confidence: float


@router.get("/nodes", response_model=List[TorNodeResponse])
async def get_nodes(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    country: Optional[str] = None,
    is_guard: Optional[bool] = None,
    is_exit: Optional[bool] = None,
    db: Session = Depends(get_db),
):
    """Get list of Tor nodes with pagination and filters."""
    query = db.query(TorNode)

    if country:
        query = query.filter(TorNode.country == country)
    if is_guard is not None:
        query = query.filter(TorNode.is_guard == is_guard)
    if is_exit is not None:
        query = query.filter(TorNode.is_exit == is_exit)

    nodes = query.offset(skip).limit(limit).all()
    return nodes


@router.get("/guard-nodes", response_model=List[TorNodeResponse])
async def get_guard_nodes(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    """Get guard nodes."""
    nodes = (
        db.query(TorNode)
        .filter(TorNode.is_guard == True)
        .offset(skip)
        .limit(limit)
        .all()
    )
    return nodes


@router.get("/exit-nodes", response_model=List[TorNodeResponse])
async def get_exit_nodes(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    """Get exit nodes."""
    nodes = (
        db.query(TorNode)
        .filter(TorNode.is_exit == True)
        .offset(skip)
        .limit(limit)
        .all()
    )
    return nodes


@router.post("/ingest")
async def trigger_ingestion(db: Session = Depends(get_db)):
    """Manually trigger Tor data ingestion."""
    from app.tor_scraper.ingest import ingest_relays
    try:
        count = await ingest_relays(db)
        return {
            "message": "Tor data ingestion completed",
            "nodes_ingested": count
        }
    except Exception as e:
        from fastapi import HTTPException
        raise HTTPException(status_code=500, detail=f"Failed to ingest Tor data: {str(e)}")


@router.get("/node/{node_id}", response_model=TorNodeResponse)
async def get_node(node_id: int, db: Session = Depends(get_db)):
    """Get specific node by ID."""
    node = db.query(TorNode).filter(TorNode.id == node_id).first()
    if not node:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Node not found")
    return node


@router.get("/path/suggest", response_model=PathSuggestion)
async def suggest_path(
    destination_ip: str = Query(..., description="Destination IP address"),
    db: Session = Depends(get_db),
):
    """
    Suggest a Tor path (Guard → Middle → Exit) for a destination IP.

    This is a simplified suggestion algorithm. In production, this would
    consider exit policies, bandwidth, uptime, and other factors.
    """
    # Get a guard node (prefer high bandwidth, stable)
    guard = (
        db.query(TorNode)
        .filter(TorNode.is_guard == True)
        .filter(TorNode.bandwidth > 0)
        .order_by(TorNode.bandwidth.desc())
        .first()
    )

    # Get a middle node
    middle = (
        db.query(TorNode)
        .filter(TorNode.is_middle == True)
        .filter(TorNode.bandwidth > 0)
        .order_by(TorNode.bandwidth.desc())
        .first()
    )

    # Get an exit node (prefer one that allows the destination)
    # Simplified: just get a high-bandwidth exit
    exit_node = (
        db.query(TorNode)
        .filter(TorNode.is_exit == True)
        .filter(TorNode.bandwidth > 0)
        .order_by(TorNode.bandwidth.desc())
        .first()
    )

    if not guard or not middle or not exit_node:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Could not find suitable path nodes")

    # Simple confidence calculation
    confidence = 0.7  # Placeholder

    return PathSuggestion(
        guard=TorNodeResponse.model_validate(guard),
        middle=TorNodeResponse.model_validate(middle),
        exit=TorNodeResponse.model_validate(exit_node),
        confidence=confidence,
    )

