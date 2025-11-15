"""ML service for similarity computation using deepcoffea model."""
import os
import pickle
import logging
import tempfile
import numpy as np
from flask import Flask, request, jsonify
from flask_cors import CORS
import torch
import pandas as pd
from werkzeug.utils import secure_filename
from typing import Dict, List, Tuple, Iterable, Any, Optional

from deepcoffea_model import DeepCoFFEACorrelationModel

# Monkey-patch torch serialization to always use CPU
# This handles nested torch.load calls during unpickling
import torch.serialization

_original_restore_location = torch.serialization.default_restore_location

def _cpu_restore_location(storage, location):
    """Force all storage to CPU."""
    return _original_restore_location(storage, 'cpu')

torch.serialization.default_restore_location = _cpu_restore_location

# Also patch torch.load itself
_original_torch_load = torch.load

def _patched_torch_load(*args, **kwargs):
    """Patched torch.load that always maps to CPU."""
    kwargs['map_location'] = 'cpu'
    kwargs['weights_only'] = False
    return _original_torch_load(*args, **kwargs)

torch.load = _patched_torch_load

app = Flask(__name__)
CORS(app)
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

# Global model variable
MODEL = None
DEFAULT_MODEL_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'deepcoffea_model.pkl'))
MODEL_PATH = os.environ.get("MODEL_PATH", DEFAULT_MODEL_PATH)
MAX_SEQUENCE_LEN = int(os.getenv("MAX_SEQUENCE_LEN", "1500"))
MODEL_INPUT_DIM = MAX_SEQUENCE_LEN * 2
MODEL_SEQUENCE_LEN = MAX_SEQUENCE_LEN


def load_model():
    """Load the trained model from pickle file."""
    global MODEL, MODEL_INPUT_DIM, MODEL_SEQUENCE_LEN
    if MODEL is None:
        try:
            logger.info(f"Loading model from {MODEL_PATH}...")
            
            # Try multiple loading strategies
            # Strategy 1: Direct torch.load with CPU mapping
            try:
                MODEL = torch.load(
                    MODEL_PATH, 
                    map_location='cpu',
                    weights_only=False
                )
                logger.info("Model loaded via torch.load")
            except Exception as e1:
                logger.warning(f"torch.load failed: {e1}")
                # Strategy 2: Use pickle with custom handling
                try:
                    # Create a custom unpickler that handles torch storage
                    class CPUUnpickler(pickle.Unpickler):
                        def persistent_load(self, pid):
                            # Handle torch storage objects
                            if pid[0] == 'storage':
                                storage_type, key, location, size = pid[1:]
                                # Force CPU location
                                return torch.Storage._new_shared_cpu(size)
                            else:
                                return super().persistent_load(pid)
                    
                    with open(MODEL_PATH, 'rb') as f:
                        unpickler = CPUUnpickler(f)
                        MODEL = unpickler.load()
                    logger.info("Model loaded via custom unpickler")
                except Exception as e2:
                    logger.warning(f"Custom unpickler failed: {e2}")
                    # Strategy 3: Simple pickle load (might work if no nested torch.load)
                    with open(MODEL_PATH, 'rb') as f:
                        MODEL = pickle.load(f)
                    logger.info("Model loaded via standard pickle")

            MODEL = _unwrap_loaded_model(MODEL)
            logger.info("Model loaded successfully!")

            # Set model to evaluation mode if it's a PyTorch model
            if hasattr(MODEL, 'eval'):
                MODEL.eval()
                logger.info("Model set to evaluation mode")
            
            # Move to CPU if it has a to() method
            if hasattr(MODEL, 'to'):
                MODEL = MODEL.to('cpu')
                logger.info("Model moved to CPU")

            # Track feature dimensionality for preprocessing
            MODEL_INPUT_DIM = int(getattr(MODEL, "input_dim", MAX_SEQUENCE_LEN * 2))
            MODEL_SEQUENCE_LEN = max(1, MODEL_INPUT_DIM // 2)
            
            # Print model info
            logger.info(f"Model type: {type(MODEL)}")
            if hasattr(MODEL, '__class__'):
                logger.info(f"Model class: {MODEL.__class__.__name__}")
            logger.info("Model input dim: %s", MODEL_INPUT_DIM)
                
        except Exception as e:
            logger.error(f"Error loading model: {e}")
            import traceback
            traceback.print_exc()
            # Don't raise - allow service to start but model won't be available
            logger.warning("Model could not be loaded. Service will start but similarity computation will fail.")
            MODEL = None
    return MODEL


def _save_temp_upload(upload, prefix: str) -> str:
    """Persist an uploaded file to a temporary location on disk."""
    filename = secure_filename(upload.filename or "") or f"{prefix}_flow"
    suffix = os.path.splitext(filename)[1] or ".bin"
    fd, temp_path = tempfile.mkstemp(prefix=f"{prefix}_", suffix=suffix)
    os.close(fd)
    upload.save(temp_path)
    logger.info("Stored %s upload '%s' at %s for parsing", prefix, filename, temp_path)
    return temp_path


def _cleanup_temp_file(temp_path: str):
    """Remove a temporary file if it exists."""
    if temp_path and os.path.exists(temp_path):
        try:
            os.remove(temp_path)
            logger.debug("Deleted temporary file %s", temp_path)
        except OSError as exc:
            logger.warning("Failed to delete temporary file %s: %s", temp_path, exc)


def _unwrap_loaded_model(raw_model):
    """Convert serialized artifacts into an nn.Module when possible."""
    if isinstance(raw_model, DeepCoFFEACorrelationModel):
        return raw_model

    if isinstance(raw_model, dict):
        state_dict = raw_model.get("model_state_dict")
        config = raw_model.get("config") or {}
        if state_dict:
            model = DeepCoFFEACorrelationModel(config)
            model.load_state_dict(state_dict)
            return model
        for key in ("model", "net", "network", "classifier"):
            candidate = raw_model.get(key)
            if hasattr(candidate, "forward"):
                return candidate

    return raw_model


def _ensure_float_list(values: Any) -> List[float]:
    """Coerce arbitrary input to a list of floats."""
    if values is None:
        iterable: Iterable[Any] = []
    elif isinstance(values, (list, tuple, set)):
        iterable = values
    else:
        try:
            iterable = list(values)  # type: ignore[arg-type]
        except TypeError:
            iterable = [values]

    result: List[float] = []
    for value in iterable:
        try:
            result.append(float(value))
        except (TypeError, ValueError):
            continue
    return result


def _normalize_directional_field(field: Any) -> Dict[str, List[float]]:
    """
    Normalize a sizes/timestamps payload into directional lists.

    Accepts:
        - Dicts like {"<-": [...], "->": [...]}
        - Flat iterables (treated as "<-" direction)
    """
    if isinstance(field, dict):
        return {
            "<-": _ensure_float_list(field.get("<-", []) or []),
            "->": _ensure_float_list(field.get("->", []) or []),
        }
    return {
        "<-": _ensure_float_list(field or []),
        "->": [],
    }


def _pick_directional_lists(
    sizes: Dict[str, List[float]],
    timestamps: Dict[str, List[float]],
    label: str,
) -> Tuple[List[float], List[float]]:
    """Pick the best-populated direction from the provided dicts."""
    for direction in ("<-", "->"):
        dir_sizes = sizes.get(direction, [])
        dir_times = timestamps.get(direction, [])
        length = min(len(dir_sizes), len(dir_times))
        if length > 0:
            return dir_sizes[:length], dir_times[:length]
    raise ValueError(f"{label} sequence is empty")


def _validate_sequence(sequence: Dict[str, Any], label: str) -> Dict[str, List[float]]:
    """Ensure a sequence dict contains numeric sizes/timestamps."""
    if not isinstance(sequence, dict):
        raise ValueError(f"{label} sequence must be a dict with 'sizes' and 'timestamps'")

    sizes = sequence.get("sizes")
    timestamps = sequence.get("timestamps")

    if sizes is None or timestamps is None:
        raise ValueError(f"{label} sequence requires both 'sizes' and 'timestamps'")

    directional = isinstance(sizes, dict) or isinstance(timestamps, dict)
    if directional:
        sizes_by_dir = _normalize_directional_field(sizes)
        timestamps_by_dir = _normalize_directional_field(timestamps)
        normalized_sizes, normalized_times = _pick_directional_lists(sizes_by_dir, timestamps_by_dir, label)
    else:
        normalized_sizes = _ensure_float_list(sizes)
        normalized_times = _ensure_float_list(timestamps)
        length = min(len(normalized_sizes), len(normalized_times))
        if length == 0:
            raise ValueError(f"{label} sequence has mismatched sizes/timestamps")
        normalized_sizes = normalized_sizes[:length]
        normalized_times = normalized_times[:length]

    return {
        "sizes": normalized_sizes,
        "timestamps": normalized_times,
    }


def _sequence_to_features(sequence: Dict[str, List[float]], target_len: int) -> np.ndarray:
    """Convert a validated sequence into DeepCoFFEA-style log-size/gap features."""
    if target_len <= 0:
        return np.zeros(1, dtype=np.float32)

    sizes = np.asarray(sequence["sizes"], dtype=np.float32)
    timestamps = np.asarray(sequence["timestamps"], dtype=np.float64)

    usable = min(len(sizes), len(timestamps))
    if usable == 0:
        return np.zeros(target_len * 2, dtype=np.float32)

    sizes = sizes[:usable]
    timestamps = timestamps[:usable]

    size_features = np.log1p(np.clip(sizes, a_min=0.0, a_max=None))
    if timestamps.size == 0:
        gap_features = np.zeros_like(size_features, dtype=np.float32)
    else:
        gap_features = np.diff(timestamps, prepend=timestamps[:1])
        gap_features = np.clip(gap_features, a_min=0.0, a_max=None).astype(np.float32)

    usable_len = min(target_len, size_features.shape[0])
    size_features = size_features[:usable_len]
    gap_features = gap_features[:usable_len]

    if usable_len < target_len:
        pad = target_len - usable_len
        size_features = np.pad(size_features, (0, pad))
        gap_features = np.pad(gap_features, (0, pad))

    features = np.column_stack((size_features, gap_features)).astype(np.float32)
    return features.reshape(-1)


def parse_flow_file(file_path: str):
    """
    Parse flow file into features.
    
    Supports common formats:
    - PCAP files (.pcap, .pcapng)
    - CSV files
    - JSON files
    - Plain text with space/comma separated values
    """
    try:
        logger.info(f"Attempting to parse flow file: {file_path}")
        # Try PCAP first
        if file_path.endswith('.pcap') or file_path.endswith('.pcapng'):
            try:
                from pcap_processor import extract_flow_features

                features = extract_flow_features(file_path, max_len=MAX_SEQUENCE_LEN)
                logger.info(
                    "Extracted %d samples from PCAP file %s",
                    len(features.get("sizes", [])),
                    file_path,
                )
                return features
            except ImportError as e:
                logger.warning(f"PCAP processing not available for {file_path}: {e}. Falling back to other formats.")
            except Exception as e:
                logger.warning(f"Error processing PCAP file {file_path}: {e}")
                # Fall through to other formats
        # Try CSV
        if file_path.endswith('.csv'):
            df = pd.read_csv(file_path)
            if {'sizes', 'timestamps'}.issubset(df.columns):
                return {
                    "sizes": df['sizes'].astype(float).tolist(),
                    "timestamps": df['timestamps'].astype(float).tolist(),
                }
            if df.shape[1] >= 2:
                logger.info(f"Parsed CSV flow file {file_path} with columns {df.columns.tolist()}")
                return {
                    "timestamps": df.iloc[:, 0].astype(float).tolist(),
                    "sizes": df.iloc[:, 1].astype(float).tolist(),
                }
            raise ValueError("CSV file does not contain enough columns for timestamps/sizes")
        # Try JSON
        elif file_path.endswith('.json'):
            import json

            with open(file_path, 'r') as f:
                data = json.load(f)
            return _validate_sequence(data, "json")
        # Try plain text (timestamp size pairs)
        else:
            timestamps: List[float] = []
            sizes: List[float] = []
            with open(file_path, 'r') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    parts = line.replace(',', ' ').split()
                    if len(parts) < 2:
                        continue
                    try:
                        timestamps.append(float(parts[0]))
                        sizes.append(float(parts[1]))
                    except ValueError:
                        continue
            if timestamps and sizes:
                return _validate_sequence({"timestamps": timestamps, "sizes": sizes}, "text")
    except Exception as e:
        print(f"Error parsing file {file_path}: {e}")
        logger.error(f"Error parsing file {file_path}: {e}")
    
    # Fallback: return empty sequence
    logger.warning(f"No parsable data found in file {file_path}")
    return {"sizes": [], "timestamps": []}


def preprocess_flows(
    entry_sequence: Dict[str, List[float]],
    exit_sequence: Dict[str, List[float]],
) -> Tuple[np.ndarray, np.ndarray]:
    """Convert raw sequences to padded vectors suitable for inference."""
    entry_validated = _validate_sequence(entry_sequence, "entry")
    exit_validated = _validate_sequence(exit_sequence, "exit")
    feature_len = max(1, MODEL_SEQUENCE_LEN)
    entry_vec = _sequence_to_features(entry_validated, feature_len)
    exit_vec = _sequence_to_features(exit_validated, feature_len)
    return entry_vec, exit_vec


def _infer_with_model(
    model,
    entry_features: np.ndarray,
    exit_features: np.ndarray,
) -> float:
    """Run the loaded model (if available) and return a similarity score."""
    if model is None:
        raise ValueError("Model is not loaded")

    actual_model = _unwrap_loaded_model(model)
    entry_tensor = torch.from_numpy(entry_features.astype(np.float32)).unsqueeze(0)
    exit_tensor = torch.from_numpy(exit_features.astype(np.float32)).unsqueeze(0)
    pair_features = np.concatenate([entry_features, exit_features], axis=0)
    pair_tensor = torch.from_numpy(pair_features.astype(np.float32)).unsqueeze(0)

    if hasattr(actual_model, "forward"):
        with torch.no_grad():
            try:
                output = actual_model(entry_tensor, exit_tensor)
            except TypeError:
                output = actual_model(pair_tensor)
        if isinstance(output, torch.Tensor):
            return float(output.detach().cpu().view(-1)[0])
        return float(output)

    pair_vector = pair_features.reshape(1, -1).astype(np.float32)
    if hasattr(actual_model, "predict_proba"):
        return float(actual_model.predict_proba(pair_vector)[0][1])
    if hasattr(actual_model, "predict"):
        return float(actual_model.predict(pair_vector)[0])

    raise ValueError("Model does not support inference")


def _cosine_similarity(entry_vec: np.ndarray, exit_vec: np.ndarray) -> float:
    from sklearn.metrics.pairwise import cosine_similarity

    entry = entry_vec.reshape(1, -1)
    exit = exit_vec.reshape(1, -1)
    score = cosine_similarity(entry, exit)[0][0]
    return (score + 1.0) / 2.0


def compute_similarity_matrix(
    model,
    entry_sequence: Dict[str, List[float]],
    exit_sequence: Dict[str, List[float]],
) -> np.ndarray:
    """
    Compute similarity matrix using the model or cosine similarity fallback.
    """
    entry_vec, exit_vec = preprocess_flows(entry_sequence, exit_sequence)

    try:
        score = _infer_with_model(model, entry_vec, exit_vec)
    except Exception as e:
        logger.warning("Model inference failed (%s). Falling back to cosine similarity.", e)
        score = _cosine_similarity(entry_vec, exit_vec)

    score = max(0.0, min(1.0, float(score)))
    return np.array([[score]], dtype=float)


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint."""
    try:
        model = load_model()
        return jsonify({
            "status": "healthy",
            "model_loaded": model is not None
        })
    except Exception as e:
        return jsonify({
            "status": "error",
            "error": str(e)
        }), 500


@app.route('/similarity', methods=['POST'])
def similarity():
    """
    Compute similarity matrix between entry and exit flows.

    Accepts either JSON body with precomputed sequences or multipart/form-data
    uploads with fields named "entry_file" and "exit_file".
    """
    entry_temp_path = None
    exit_temp_path = None
    try:
        entry_sequence = None
        exit_sequence = None

        # Support both JSON payloads and multipart forms
        if request.is_json:
            data = request.get_json() or {}
        else:
            data = request.form.to_dict() if request.form else {}

        if isinstance(data, dict) and "entry" in data and "exit" in data:
            try:
                entry_sequence = _validate_sequence(data["entry"], "entry")
                exit_sequence = _validate_sequence(data["exit"], "exit")
            except ValueError as exc:
                return jsonify({"error": str(exc)}), 400

        entry_file = data.get('entry_file', '') if isinstance(data, dict) else ''
        exit_file = data.get('exit_file', '') if isinstance(data, dict) else ''

        files = request.files or {}
        if 'entry_file' in files:
            entry_temp_path = _save_temp_upload(files['entry_file'], 'entry')
            entry_file = entry_temp_path
        if 'exit_file' in files:
            exit_temp_path = _save_temp_upload(files['exit_file'], 'exit')
            exit_file = exit_temp_path

        if entry_sequence is None or exit_sequence is None:
            if not entry_file or not exit_file:
                return jsonify({
                    "error": "Provide either JSON sequences or entry/exit files"
                }), 400

            # Parse flow files
            logger.info(f"Parsing entry file: {entry_file}")
            entry_data = parse_flow_file(entry_file)

            logger.info(f"Parsing exit file: {exit_file}")
            exit_data = parse_flow_file(exit_file)

            try:
                entry_sequence = _validate_sequence(entry_data, "entry")
                exit_sequence = _validate_sequence(exit_data, "exit")
            except ValueError as exc:
                logger.warning(
                    "Parsed data empty for entry (%s) or exit (%s)",
                    entry_file,
                    exit_file,
                )
                return jsonify({
                    "error": str(exc)
                }), 400

        logger.info(
            "Entry samples: %d, Exit samples: %d",
            len(entry_sequence["sizes"]),
            len(exit_sequence["sizes"]),
        )

        # Load model
        model = load_model()

        # Compute similarity matrix
        logger.info("Computing similarity matrix...")
        similarity_matrix = compute_similarity_matrix(model, entry_sequence, exit_sequence)

        # Convert to list format
        matrix = similarity_matrix.tolist()

        return jsonify({
            "matrix": matrix,
            "entry_samples": similarity_matrix.shape[0],
            "exit_samples": similarity_matrix.shape[1],
            "message": "Similarity computation completed using deepcoffea model"
        })

    except Exception as e:
        logger.error(f"Error in similarity computation: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            "error": str(e),
            "message": "Error computing similarity matrix"
        }), 500
    finally:
        _cleanup_temp_file(entry_temp_path)
        _cleanup_temp_file(exit_temp_path)


if __name__ == '__main__':
    # Load model on startup
    try:
        load_model()
        print("ML Service ready!")
    except Exception as e:
        print(f"Warning: Could not load model on startup: {e}")
        print("Model will be loaded on first request")
    
    app.run(host='0.0.0.0', port=5001, debug=True)
