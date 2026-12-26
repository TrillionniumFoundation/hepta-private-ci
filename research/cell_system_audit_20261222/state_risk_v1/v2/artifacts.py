"""Local immutable-artifact helpers and append-only work accounting."""
import hashlib
import json
from pathlib import Path
import platform
import time
import numpy as np
import scipy

ROOT = Path(__file__).resolve().parent.parent


def plain(value):
    if isinstance(value, dict):
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    return value


def write_json(path, value):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(plain(value), indent=2, allow_nan=False) + "\n")


def read_json(path):
    return json.loads(Path(path).read_text())


def identity(path):
    path = Path(path)
    content = path.read_bytes()
    return {"sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}


def environment():
    return {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
            "platform": platform.platform(), "actual_native_calls": 0}


def log_work(path, event, **fields):
    record = {"event": event, "monotonic_seconds": time.monotonic(), **plain(fields)}
    with Path(path).open("a") as handle:
        handle.write(json.dumps(record, allow_nan=False) + "\n")


def load_models(path):
    data = read_json(path)
    head = {key: np.asarray(value, dtype=np.int64 if key.endswith("q24") else np.float64)
            for key, value in data["affine_head"].items()}
    model = data["observer_model"].copy()
    for key in ("means", "nuisance_grid", "nuisance_direction_prior", "event_prior"):
        model[key] = np.asarray(model[key], dtype=np.float64)
    return head, model, data
