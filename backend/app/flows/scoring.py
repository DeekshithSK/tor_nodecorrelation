"""Correlation scoring model."""
from typing import Dict, List, Tuple, Any
from sqlalchemy.orm import Session

from app.db.models import TorNode, CorrelationResult


def compute_final_score(
    ml_similarity: float,
    timing_score: float,
    relay_flag_weight: float,
    guard_bandwidth_weight: float,
) -> float:
    """
    Compute final correlation score.

    Formula:
    final_score = (0.6 * ml_similarity) + (0.2 * timing_score) +
                  (0.15 * relay_flag_weight) + (0.05 * guard_bandwidth_weight)
    """
    return (
        0.6 * ml_similarity +
        0.2 * timing_score +
        0.15 * relay_flag_weight +
        0.05 * guard_bandwidth_weight
    )


def compute_timing_score(entry_timestamps: List[float], exit_timestamps: List[float]) -> float:
    """
    Compute timing alignment score between entry and exit flows.

    Returns:
        Score between 0.0 and 1.0
    """
    if not entry_timestamps or not exit_timestamps:
        return 0.0

    # Simple correlation: check if timestamps align within a window
    # More sophisticated: cross-correlation, DTW, etc.
    entry_avg = sum(entry_timestamps) / len(entry_timestamps)
    exit_avg = sum(exit_timestamps) / len(exit_timestamps)

    # Normalize difference (assuming max 1 hour difference)
    max_diff = 3600.0
    diff = abs(entry_avg - exit_avg)
    score = max(0.0, 1.0 - (diff / max_diff))
    return score


def compute_relay_flag_weight(node: TorNode) -> float:
    """
    Compute weight based on relay flags.

    Higher weight for Guard nodes, lower for Exit-only nodes.
    """
    if node.is_guard and not node.is_exit:
        return 1.0
    elif node.is_guard and node.is_exit:
        return 0.8
    elif node.is_exit:
        return 0.5
    else:
        return 0.3


def compute_bandwidth_weight(node: TorNode) -> float:
    """
    Compute weight based on guard node bandwidth.

    Normalized to 0.0-1.0 range.
    """
    if not node.bandwidth or node.bandwidth == 0:
        return 0.0

    # Normalize: assume max bandwidth is 1GB/s
    max_bandwidth = 1_000_000_000
    normalized = min(1.0, node.bandwidth / max_bandwidth)
    return normalized


def get_top_candidates(
    db: Session,
    similarity_matrix: Dict[Tuple[int, int], float],
    entry_flow_id: int,
    exit_flow_id: int,
    timing_score: float,
    top_n: int = 5,
) -> List[Dict[str, Any]]:
    """
    Get top N correlation candidates with scores and explanations.

    Args:
        db: Database session
        similarity_matrix: Dict mapping (entry_idx, exit_idx) -> similarity score
        entry_flow_id: Entry flow ID
        exit_flow_id: Exit flow ID
        timing_score: Computed timing alignment score
        top_n: Number of top candidates to return

    Returns:
        List of candidate dictionaries with scores and metadata
    """
    # Get guard nodes (potential entry nodes) and exit nodes
    guard_nodes = db.query(TorNode).filter(TorNode.is_guard == True).all()
    exit_nodes = db.query(TorNode).filter(TorNode.is_exit == True).all()

    if not guard_nodes:
        # Return empty list if no guard nodes available
        return []

    candidates = []

    # If similarity matrix is empty or has only placeholder, use fallback scoring
    has_real_data = len(similarity_matrix) > 0 and similarity_matrix.get((0, 0), 0) != 0.5
    
    # Get the best similarity scores for each guard node
    # Map guard nodes to entry flow indices (simplified: use node index modulo matrix size)
    max_entry_idx = max([k[0] for k in similarity_matrix.keys()], default=0) if similarity_matrix else 0
    max_exit_idx = max([k[1] for k in similarity_matrix.keys()], default=0) if similarity_matrix else 0
    
    for guard_idx, guard_node in enumerate(guard_nodes):
        # Find best matching exit node and similarity score
        best_ml_sim = 0.0
        best_exit_node = None
        best_exit_idx = -1
        
        if has_real_data and similarity_matrix:
            # Try to find best similarity match for this guard
            # Use guard index modulo to map to entry flow indices
            entry_idx = guard_idx % (max_entry_idx + 1) if max_entry_idx > 0 else 0
            
            # Find best exit match for this entry
            for (e_idx, ex_idx), sim_score in similarity_matrix.items():
                if e_idx == entry_idx and sim_score > best_ml_sim:
                    best_ml_sim = sim_score
                    best_exit_idx = ex_idx
        
        # If no good match found, use average similarity or fallback
        if best_ml_sim == 0.0:
            if similarity_matrix:
                # Use average similarity as fallback
                all_scores = [v for k, v in similarity_matrix.items() if k[0] == (guard_idx % (max_entry_idx + 1) if max_entry_idx > 0 else 0)]
                best_ml_sim = sum(all_scores) / len(all_scores) if all_scores else 0.5
            else:
                best_ml_sim = 0.5  # Fallback
        
        # Select exit node (use best match or random high-bandwidth exit)
        if best_exit_idx >= 0 and best_exit_idx < len(exit_nodes):
            best_exit_node = exit_nodes[best_exit_idx % len(exit_nodes)]
        elif exit_nodes:
            # Fallback: use highest bandwidth exit
            best_exit_node = max(exit_nodes, key=lambda n: n.bandwidth or 0)
        else:
            best_exit_node = None
        
        flag_weight = compute_relay_flag_weight(guard_node)
        bw_weight = compute_bandwidth_weight(guard_node)

        final_score = compute_final_score(best_ml_sim, timing_score, flag_weight, bw_weight)

        explanation = (
            f"ML similarity: {best_ml_sim:.3f}, Timing: {timing_score:.3f}, "
            f"Flags: {flag_weight:.3f}, Bandwidth: {bw_weight:.3f}"
        )

        candidates.append({
            "node_id": guard_node.id,
            "exit_node_id": best_exit_node.id if best_exit_node else None,
            "fingerprint": guard_node.fingerprint,
            "nickname": guard_node.nickname,
            "ip_address": guard_node.ip_address,
            "country": guard_node.country,
            "final_score": final_score,
            "ml_similarity": best_ml_sim,
            "timing_score": timing_score,
            "relay_flag_weight": flag_weight,
            "guard_bandwidth_weight": bw_weight,
            "confidence_explanation": explanation,
        })

    # Sort by final score and return top N
    candidates.sort(key=lambda x: x["final_score"], reverse=True)
    return candidates[:top_n]

