"""Database models."""
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    DateTime,
    Text,
    Boolean,
    ForeignKey,
    JSON,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base


class TorNode(Base):
    """Tor relay node model."""

    __tablename__ = "tor_nodes"

    id = Column(Integer, primary_key=True, index=True)
    fingerprint = Column(String, unique=True, index=True, nullable=False)
    nickname = Column(String, index=True)
    ip_address = Column(String, index=True)
    country = Column(String, index=True)
    flags = Column(String)  # Comma-separated: Guard,Exit,Middle,etc
    is_guard = Column(Boolean, default=False, index=True)
    is_exit = Column(Boolean, default=False, index=True)
    is_middle = Column(Boolean, default=False, index=True)
    bandwidth = Column(Integer)  # Bytes per second
    uptime = Column(Integer)  # Seconds
    exit_policy = Column(Text)
    last_seen = Column(DateTime, default=func.now())
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


class FlowEntry(Base):
    """Entry flow upload model."""

    __tablename__ = "flow_entries"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    file_size = Column(Integer)
    uploaded_at = Column(DateTime, default=func.now())
    file_metadata = Column(JSON, default=dict)


class FlowExit(Base):
    """Exit flow upload model."""

    __tablename__ = "flow_exits"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    file_size = Column(Integer)
    uploaded_at = Column(DateTime, default=func.now())
    file_metadata = Column(JSON, default=dict)


class CorrelationRun(Base):
    """Correlation analysis run model."""

    __tablename__ = "correlation_runs"

    id = Column(Integer, primary_key=True, index=True)
    entry_flow_id = Column(Integer, ForeignKey("flow_entries.id"))
    exit_flow_id = Column(Integer, ForeignKey("flow_exits.id"))
    status = Column(String, default="pending")  # pending, running, completed, failed
    started_at = Column(DateTime, default=func.now())
    completed_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)

    entry_flow = relationship("FlowEntry", foreign_keys=[entry_flow_id])
    exit_flow = relationship("FlowExit", foreign_keys=[exit_flow_id])
    results = relationship("CorrelationResult", back_populates="correlation_run")


class CorrelationResult(Base):
    """Correlation result model."""

    __tablename__ = "correlation_results"

    id = Column(Integer, primary_key=True, index=True)
    correlation_run_id = Column(Integer, ForeignKey("correlation_runs.id"), nullable=False)
    entry_node_id = Column(Integer, ForeignKey("tor_nodes.id"), nullable=True)
    exit_node_id = Column(Integer, ForeignKey("tor_nodes.id"), nullable=True)
    ml_similarity = Column(Float)
    timing_score = Column(Float)
    relay_flag_weight = Column(Float)
    guard_bandwidth_weight = Column(Float)
    final_score = Column(Float, index=True)
    confidence_explanation = Column(Text)
    path_candidates = Column(JSON, default=list)
    created_at = Column(DateTime, default=func.now())

    correlation_run = relationship("CorrelationRun", back_populates="results")
    entry_node = relationship("TorNode", foreign_keys=[entry_node_id])
    exit_node = relationship("TorNode", foreign_keys=[exit_node_id])

