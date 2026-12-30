"""Shared frozen data, identity, feature, and metric operations for both stages."""

from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import time
import urllib.request

for name in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[name] = "1"

import numpy as np
import scipy
from scipy.special import logsumexp

from hcsn_numpy import features

HERE = Path(__file__).resolve().parent


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def file_sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def arrays_sha256(arrays):
    digest = hashlib.sha256()
    for name in sorted(arrays):
        value = np.ascontiguousarray(arrays[name], dtype="<f8")
        header = json.dumps([name, list(value.shape), "float64-le"], separators=(",", ":")).encode()
        digest.update(len(header).to_bytes(8, "little"))
        digest.update(header)
        digest.update(value.tobytes())
    return digest.hexdigest()


def jsonable(value):
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    return value


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(jsonable(value), indent=2, allow_nan=False) + "\n")
    temporary.replace(path)


def verify_sources(expected_hash):
    path = HERE / "SOURCE_MANIFEST.json"
    if file_sha256(path) != expected_hash:
        raise RuntimeError("The supplied frozen source-manifest hash does not match")
    manifest = json.loads(path.read_text())
    for item in manifest["files"]:
        file_path = HERE / item["path"]
        if not file_path.resolve().is_relative_to(HERE):
            raise RuntimeError("Source-manifest path leaves the frozen source directory")
        if file_path.stat().st_size != item["bytes"] or file_sha256(file_path) != item["sha256"]:
            raise RuntimeError("Frozen source bytes changed: " + item["path"])
    protocol = json.loads((HERE / "PROTOCOL.json").read_text())
    if file_sha256(HERE / "INPUT_MANIFEST.json") != protocol["dataset_manifest_sha256"]:
        raise RuntimeError("The frozen dataset manifest changed")
    return protocol, json.loads((HERE / "INPUT_MANIFEST.json").read_text())


def partitions(protocol):
    order = np.random.default_rng(protocol["partition"]["seed"]).permutation(60000)
    result = {"fit": order[:2000], "protect": order[2000:2400],
              "calibration": order[2400:3400], "test": np.arange(10000)}
    for name, values in result.items():
        actual = hashlib.sha256(values.astype("<i8").tobytes()).hexdigest()
        if actual != protocol["partition"]["index_sha256"][name]:
            raise RuntimeError("Frozen partition changed: " + name)
    if len(np.unique(np.concatenate([result[k] for k in ("fit", "protect", "calibration")]))) != 3400:
        raise RuntimeError("Training-source partitions overlap")
    return result


def fetch_blob(role, stage, manifest, cache, events):
    allowed = {1: {"train_images", "train_labels"}, 2: {"test_images", "test_labels"}}
    if role not in allowed.get(stage, set()):
        raise RuntimeError("Data access is not allowed in this frozen stage")
    item = next(row for row in manifest["files"] if row["role"] == role)
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / item["name"]

    def verified(data):
        return (len(data) == item["compressed_bytes"]
                and hashlib.sha256(data).hexdigest() == item["sha256"]
                and hashlib.md5(data).hexdigest() == item["md5"])

    if path.exists():
        if not verified(path.read_bytes()):
            raise RuntimeError("Cached dataset bytes failed the frozen checksums")
        events.append({"event": "verified_cache_read", "role": role, "at_utc": utc_now(),
                       "bytes": path.stat().st_size, "sha256": item["sha256"]})
        return path
    failures = []
    for url in item["urls"]:
        started = time.perf_counter()
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Hepta-stable-transport-audit/1"})
            with urllib.request.urlopen(request, timeout=30) as response:
                data = response.read(item["compressed_bytes"] + 1)
            if not verified(data):
                raise RuntimeError("Downloaded bytes do not match both frozen checksums and length")
            path.write_bytes(data)
            events.append({"event": "verified_download", "role": role, "at_utc": utc_now(),
                           "url": url, "bytes": len(data), "sha256": item["sha256"],
                           "wall_seconds": time.perf_counter() - started})
            return path
        except Exception as error:
            record = {"event": "download_failed", "role": role, "url": url,
                      "wall_seconds": time.perf_counter() - started,
                      "error_type": type(error).__name__, "at_utc": utc_now()}
            failures.append(record)
            events.append(record)
    raise RuntimeError("All frozen identical-byte dataset URLs failed: " + repr(failures))


def read_images(path, expected_count):
    raw = gzip.decompress(Path(path).read_bytes())
    if len(raw) != 16 + expected_count * 28 * 28 or struct.unpack(">IIII", raw[:16]) != (2051, expected_count, 28, 28):
        raise RuntimeError("Unexpected original Fashion-MNIST image IDX structure")
    return np.frombuffer(raw, dtype=np.uint8, offset=16).reshape(expected_count, 28, 28)


def read_labels(path, expected_count):
    raw = gzip.decompress(Path(path).read_bytes())
    if len(raw) != 8 + expected_count or struct.unpack(">II", raw[:8]) != (2049, expected_count):
        raise RuntimeError("Unexpected original Fashion-MNIST label IDX structure")
    labels = np.frombuffer(raw, dtype=np.uint8, offset=8)
    if np.any(labels > 9):
        raise RuntimeError("Fashion-MNIST labels are outside the frozen class range")
    return labels


def preprocess(images):
    if images.dtype != np.uint8 or images.ndim != 3 or images.shape[1:] != (28, 28):
        raise ValueError("Preprocessing requires raw uint8 [N,28,28] images")
    padded = np.pad(images, ((0, 0), (2, 2), (2, 2)), mode="constant")
    return padded.reshape(len(images), 8, 4, 8, 4).mean(axis=(2, 4), dtype=np.float64) / 255.


def extract_features(inputs, parameters):
    return np.concatenate([features(inputs[start:start + 512], parameters)
                           for start in range(0, len(inputs), 512)], axis=0)


def center(value):
    return value - value.mean(axis=-1, keepdims=True)


def centered_field(value):
    return value - value.mean(axis=0, keepdims=True)


def log_probabilities(hidden, field):
    scores = hidden @ field.T
    return scores - logsumexp(scores, axis=-1, keepdims=True)


def fit_head(hidden, labels):
    targets = np.full((len(hidden), 10), .1 / 9)
    targets[np.arange(len(hidden)), labels] = .9
    return np.linalg.solve(hidden.T @ hidden + .01 * np.eye(hidden.shape[1]),
                           hidden.T @ center(np.log(targets))).T


def distribution_metrics(reference_lp, candidate_lp):
    if (reference_lp.shape != candidate_lp.shape or not np.isfinite(reference_lp).all()
            or not np.isfinite(candidate_lp).all()):
        raise ValueError("Probability readouts must have matching shapes and finite log probabilities")
    raw_kl = (np.exp(reference_lp) * (reference_lp - candidate_lp)).sum(axis=1)
    if not np.isfinite(raw_kl).all():
        raise ValueError("Candidate KL evaluation is nonfinite")
    kl = np.maximum(raw_kl, 0.)
    count = len(kl) // 5
    if len(kl) % 5 or count == 0:
        raise ValueError("The frozen exact upper20 metric requires a multiple of five rows")
    tail = float(np.sort(kl)[-count:].mean())
    return {"mean_forward_kl": float(kl.mean()), "upper20_forward_kl": tail,
            "minimum_unclipped_kl": float(raw_kl.min()),
            "selection_score": float(kl.mean()) + .25 * tail,
            "prediction_disagreement": float(np.mean(reference_lp.argmax(1) != candidate_lp.argmax(1)))}


def evaluation_metrics(reference_lp, candidate_lp, labels):
    result = distribution_metrics(reference_lp, candidate_lp)
    reference_nll = -reference_lp[np.arange(len(labels)), labels]
    nll = -candidate_lp[np.arange(len(labels)), labels]
    delta = nll - reference_nll
    result.update({"rows": len(labels), "correct": int(np.count_nonzero(candidate_lp.argmax(1) == labels)),
                   "accuracy": float(np.mean(candidate_lp.argmax(1) == labels)),
                   "mean_nll": float(nll.mean()), "mean_delta_nll": float(delta.mean()),
                   "upper20_delta_nll": float(np.sort(delta)[-len(labels) // 5:].mean())})
    return result


def versions():
    return {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
            "platform": platform.platform(), "blas_threads": 1}


def process_cost(started):
    result = {"wall_seconds": time.perf_counter() - started,
              "wall_scope": "main-stage body, excluding Python imports",
              "cpu_scope": "cumulative child-process CPU, including imports"}
    try:
        import resource
        usage = resource.getrusage(resource.RUSAGE_SELF)
        result.update(cpu_user_seconds=usage.ru_utime, cpu_system_seconds=usage.ru_stime,
                      max_rss_native_units=usage.ru_maxrss,
                      max_rss_units="KiB on Linux, bytes on macOS")
    except ImportError:
        result["resource_usage_unavailable"] = True
    return result
