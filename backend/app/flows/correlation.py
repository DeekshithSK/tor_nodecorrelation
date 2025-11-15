"""Correlation orchestration."""
import asyncio
import json
from pathlib import Path
import httpx
import logging
from typing import Dict, List, Tuple, Any, Optional
from sqlalchemy.orm import Session
from datetime import datetime

from app.core.config import get_settings
from app.db.models import FlowEntry, FlowExit, CorrelationRun, CorrelationResult
from app.flows.pcap_processor import extract_flow_features
from app.flows.scoring import (
    compute_final_score,
    compute_timing_score,
    compute_relay_flag_weight,
    compute_bandwidth_weight,
    get_top_candidates,
)


settings = get_settings()
logger = logging.getLogger(__name__)


async def run_correlation(
    db: Session,
    entry_flow_id: int,
    exit_flow_id: int,
) -> CorrelationRun:
    """
    Run correlation analysis between entry and exit flows.

    Steps:
    1. Load flow files
    2. Call ML service for similarity matrix
    3. Compute timing alignment
    4. Map entry flows to guard nodes
    5. Apply scoring model
    6. Store results
    """
    # Create correlation run
    correlation_run = CorrelationRun(
        entry_flow_id=entry_flow_id,
        exit_flow_id=exit_flow_id,
        status="running",
    )
    db.add(correlation_run)
    db.commit()
    db.refresh(correlation_run)

    try:
        # Load flow files
        entry_flow = db.query(FlowEntry).filter(FlowEntry.id == entry_flow_id).first()
        exit_flow = db.query(FlowExit).filter(FlowExit.id == exit_flow_id).first()

        if not entry_flow or not exit_flow:
            raise ValueError("Flow files not found")

        # Step 1: Parse flow files (simplified - in production, use proper parsers)
        entry_timestamps = _parse_flow_timestamps(entry_flow.file_path)
        exit_timestamps = _parse_flow_timestamps(exit_flow.file_path)

        # Step 2: Call ML service
        similarity_matrix = await _call_ml_service(entry_flow.file_path, exit_flow.file_path)

        # Step 3: Compute timing alignment
        timing_score = compute_timing_score(entry_timestamps, exit_timestamps)

        _persist_similarity_matrix(correlation_run.id, similarity_matrix)

        # Step 4 & 5: Get top candidates with scoring
        candidates = get_top_candidates(
            db,
            similarity_matrix,
            entry_flow_id,
            exit_flow_id,
            timing_score,
            top_n=5,
        )

        # Step 6: Store results
        for candidate in candidates:
            # Build path candidates for this result
            path_candidates = []
            if candidate.get("exit_node_id"):
                # Create a simple path candidate: guard -> middle -> exit
                # In production, this would analyze actual Tor circuit paths
                path_candidates.append({
                    "guard_id": candidate["node_id"],
                    "exit_id": candidate["exit_node_id"],
                    "confidence": candidate["final_score"],
                    "path_type": "guard_to_exit"
                })
            
            result = CorrelationResult(
                correlation_run_id=correlation_run.id,
                entry_node_id=candidate["node_id"],
                exit_node_id=candidate.get("exit_node_id"),
                ml_similarity=candidate["ml_similarity"],
                timing_score=candidate["timing_score"],
                relay_flag_weight=candidate["relay_flag_weight"],
                guard_bandwidth_weight=candidate["guard_bandwidth_weight"],
                final_score=candidate["final_score"],
                confidence_explanation=candidate["confidence_explanation"],
                path_candidates=path_candidates,
            )
            db.add(result)

        correlation_run.status = "completed"
        correlation_run.completed_at = datetime.utcnow()
        db.commit()
        db.refresh(correlation_run)

        return correlation_run

    except Exception as e:
        correlation_run.status = "failed"
        correlation_run.error_message = str(e)
        db.commit()
        db.refresh(correlation_run)
        raise


async def _call_ml_service(entry_file_path: str, exit_file_path: str) -> Dict[Tuple[int, int], float]:
    """
    Call ML service to get similarity matrix.

    Returns:
        Dictionary mapping (entry_idx, exit_idx) -> similarity score
    """
    try:
        entry_path = Path(entry_file_path)
        exit_path = Path(exit_file_path)

        if not entry_path.exists():
            raise FileNotFoundError(f"Entry flow file not found: {entry_file_path}")
        if not exit_path.exists():
            raise FileNotFoundError(f"Exit flow file not found: {exit_file_path}")

        # Extract DeepCorr-style features before sending to ML service
        entry_features, exit_features = await asyncio.gather(
            _extract_features_async(entry_path),
            _extract_features_async(exit_path),
        )

        payload = {"entry": entry_features, "exit": exit_features}

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{settings.ml_service_url}/similarity",
                json=payload,
            )
            response.raise_for_status()
            data = response.json()

            # Convert response to similarity matrix format
            # Expected format: {"matrix": [[0.8, 0.6], [0.7, 0.9]], ...}
            if "error" in data and not data.get("matrix"):
                raise RuntimeError(
                    f"ML service returned error: {data['error']}"
                )
            similarity_matrix = {}
            if "matrix" in data:
                matrix = data["matrix"]
                for i, row in enumerate(matrix):
                    for j, score in enumerate(row):
                        similarity_matrix[(i, j)] = float(score)

            return similarity_matrix
    except Exception as e:
        logger.error(
            "Error calling ML service for entry '%s' and exit '%s': %s",
            entry_file_path,
            exit_file_path,
            e,
        )
        raise RuntimeError(f"Failed to call ML service: {e}") from e


def _parse_flow_timestamps(file_path: str) -> List[float]:
    """
    Parse timestamps from flow file.

    Simplified implementation - in production, use proper flow parsers.
    """
    try:
        timestamps = []
        with open(file_path, "r") as f:
            for line in f:
                # Simplified: assume CSV or similar format with timestamp in first column
                parts = line.strip().split(",")
                if parts:
                    try:
                        ts = float(parts[0])
                        timestamps.append(ts)
                    except:
                        pass
        return timestamps if timestamps else [0.0]
    except:
        return [0.0]


def _extract_features_sync(file_path: Path) -> Dict[str, Dict[str, List[float]]]:
    return extract_flow_features(str(file_path))


async def _extract_features_async(file_path: Path) -> Dict[str, Dict[str, List[float]]]:
    return await asyncio.to_thread(_extract_features_sync, file_path)


def _matrix_file_path(run_id: int) -> Path:
    reports_dir = Path(settings.reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    return reports_dir / f"correlation_{run_id}_ml_matrix.json"


def _dict_to_matrix(similarity_matrix: Dict[Tuple[int, int], float]) -> List[List[float]]:
    if not similarity_matrix:
        return []
    max_i = max((i for i, _ in similarity_matrix.keys()), default=0)
    max_j = max((j for _, j in similarity_matrix.keys()), default=0)
    matrix = [
        [0.0 for _ in range(max_j + 1)]
        for _ in range(max_i + 1)
    ]
    for (i, j), value in similarity_matrix.items():
        if 0 <= i < len(matrix) and 0 <= j < len(matrix[0]):
            matrix[i][j] = float(value)
    return matrix


def _persist_similarity_matrix(run_id: int, similarity_matrix: Dict[Tuple[int, int], float]) -> None:
    try:
        matrix = _dict_to_matrix(similarity_matrix)
        payload = {
            "matrix": matrix,
            "entry_count": len(matrix),
            "exit_count": len(matrix[0]) if matrix else 0,
        }
        path = _matrix_file_path(run_id)
        path.write_text(json.dumps(payload))
    except Exception as exc:
        logger.warning("Failed to persist similarity matrix for run %s: %s", run_id, exc)


def _load_similarity_matrix(run_id: int) -> Optional[List[List[float]]]:
    path = _matrix_file_path(run_id)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text())
        return data.get("matrix")
    except Exception as exc:
        logger.warning("Failed to load similarity matrix for run %s: %s", run_id, exc)
        return None


def load_similarity_matrix(run_id: int) -> Optional[List[List[float]]]:
    """Public helper to retrieve persisted ML similarity matrix for a run."""
    return _load_similarity_matrix(run_id)

