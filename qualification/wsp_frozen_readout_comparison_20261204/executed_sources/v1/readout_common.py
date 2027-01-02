"""Shared fixed arithmetic and artifact checks; never imports an encoder."""
import os
for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"

import hashlib
import io
import json
from pathlib import Path
import time
import numpy as np

K = 12
ARRAY_READS = {}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def write_new(path, raw):
    path = Path(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def write_json(path, value):
    return write_new(path, json_bytes(value))


def checked_json(pin):
    raw = Path(pin["path"]).read_bytes()
    assert sha(raw) == pin["sha256"], ("JSON digest mismatch", pin["path"])
    if "bytes" in pin:
        assert len(raw) == pin["bytes"]
    return json.loads(raw)


def load_plan(root, expected):
    root = Path(root)
    raw = (root / "PLAN.json").read_bytes()
    assert sha(raw) == expected, "plan digest mismatch"
    plan = json.loads(raw)
    for name, digest in plan["executed_sources"].items():
        assert sha((root / name).read_bytes()) == digest, ("source digest mismatch", name)
    assert sha((root / "PLAN.md").read_bytes()) == plan["narrative_sha256"]
    return plan


def read_array(desc):
    raw = Path(desc["path"]).read_bytes()
    assert len(raw) == desc["bytes"] and sha(raw) == desc["sha256"], desc["path"]
    array = np.load(io.BytesIO(raw), allow_pickle=False)
    payload = desc["payload"]
    assert array.shape == tuple(payload["shape"]) and array.dtype.str == payload["dtype_str"]
    assert array.nbytes == payload["bytes"] and sha(array.tobytes(order="C")) == payload["sha256"]
    assert np.isfinite(array).all()
    ARRAY_READS[desc["path"]] = {"sha256": desc["sha256"], "bytes": len(raw), "key": desc.get("key")}
    return array


def descriptor_from_metadata(metadata, worker, key):
    logical = metadata["arrays"][key]
    candidates = [r for r in metadata["physical_files"] if r["path"] == logical["path"]]
    assert len(candidates) == 1 and logical["storage"] == "single_npy"
    row = candidates[0]
    assert logical["sha256"] == row["payload_sha256"] and logical["shape"] == row["shape"]
    return {"path": str(Path(worker) / row["path"]), "relative_path": row["path"],
            "key": key, "bytes": row["bytes"], "sha256": row["sha256"],
            "payload": {"bytes": row["payload_bytes"], "dtype_str": row["dtype_str"],
                        "shape": row["shape"], "sha256": row["payload_sha256"]}}


def metrics(scores, labels):
    assert scores.shape == (len(labels), K) and np.isfinite(scores).all()
    prediction = scores.argmax(axis=1)
    confusion = np.bincount(K * labels + prediction, minlength=K * K).reshape(K, K)
    denominator = confusion.sum(0) + confusion.sum(1)
    f1 = np.divide(2 * confusion.diagonal(), denominator, out=np.zeros(K), where=denominator != 0)
    shifted = scores - scores.max(axis=1, keepdims=True)
    exponent = np.exp(shifted)
    probabilities = exponent / exponent.sum(axis=1, keepdims=True)
    nll = np.mean(np.log(exponent.sum(axis=1)) - shifted[np.arange(len(labels)), labels])
    brier = np.mean(np.sum((probabilities - np.eye(K)[labels]) ** 2, axis=1))
    return {"count": len(labels), "correct": int(confusion.trace()),
            "accuracy": float(confusion.trace() / len(labels)), "macro_f1": float(f1.mean()),
            "softmax_temperature": 1.0, "nll": float(nll), "brier": float(brier),
            "confusion": confusion.tolist(), "class_f1": f1.tolist()}


def normalized_error(a, b):
    a, b = np.asarray(a), np.asarray(b)
    return float(np.max(np.abs(a - b)) / max(1.0, float(np.max(np.abs(a))), float(np.max(np.abs(b)))))


def raw_ce(X, y, W, b, regularization):
    logits = X @ W + b
    shifted = logits - logits.max(1, keepdims=True)
    exp = np.exp(shifted)
    probability = exp / exp.sum(1, keepdims=True)
    loss = float(np.mean(np.log(exp.sum(1)) - shifted[np.arange(len(y)), y])
                 + 0.5 * regularization * np.sum(W * W))
    probability[np.arange(len(y)), y] -= 1
    probability /= len(y)
    return loss, X.T @ probability + regularization * W, probability.sum(0), logits


def coordinate_ce(Z, y, scale, regularization, q):
    d = Z.shape[1]
    V, c = q[:d * K].reshape(d, K), q[d * K:]
    W = V / scale[:, None]
    logits = Z @ V + c
    shifted = logits - logits.max(1, keepdims=True)
    exp = np.exp(shifted)
    probability = exp / exp.sum(1, keepdims=True)
    loss = float(np.mean(np.log(exp.sum(1)) - shifted[np.arange(len(y)), y])
                 + 0.5 * regularization * np.sum(W * W))
    probability[np.arange(len(y)), y] -= 1
    probability /= len(y)
    gradient = np.concatenate(((Z.T @ probability + regularization * W / scale[:, None]).ravel(),
                               probability.sum(0)))
    return loss, gradient, logits


def coordinate_equivalence(X, y, mean, scale, regularization, q):
    d = X.shape[1]
    W = q[:d * K].reshape(d, K) / scale[:, None]
    b = q[d * K:] - mean @ W
    raw_loss, raw_W_gradient, raw_b_gradient, raw_logits = raw_ce(X, y, W, b, regularization)
    loss, gradient, logits = coordinate_ce((X - mean) / scale, y, scale, regularization, q)
    expected = np.concatenate((((raw_W_gradient - mean[:, None] * raw_b_gradient) / scale[:, None]).ravel(), raw_b_gradient))
    checks = {"objective_normalized_error": normalized_error(raw_loss, loss),
              "logit_normalized_error": normalized_error(raw_logits, logits),
              "gradient_normalized_error": normalized_error(expected, gradient),
              "raw_gradient_inf": float(max(np.max(np.abs(raw_W_gradient)), np.max(np.abs(raw_b_gradient)))),
              "coordinate_gradient_inf": float(np.max(np.abs(gradient)))}
    assert max(checks[k] for k in checks if k.endswith("error")) <= 1e-8, checks
    return checks


def synthetic_gradient_check():
    rng = np.random.default_rng(2026120401)
    X = rng.normal(size=(31, 7)) * np.geomspace(0.1, 10, 7)
    y = np.arange(31) % K
    lam = 0.013
    mean = X.mean(0)
    scale = np.sqrt(np.mean((X - mean) ** 2, axis=0) + lam)
    Z = (X - mean) / scale
    q = rng.normal(size=8 * K) * 0.03
    _, analytic, _ = coordinate_ce(Z, y, scale, lam, q)
    errors = []
    for i in range(len(q)):
        h = 1e-5 * max(1.0, abs(q[i]))
        plus, minus = q.copy(), q.copy()
        plus[i] += h
        minus[i] -= h
        numeric = (coordinate_ce(Z, y, scale, lam, plus)[0] - coordinate_ce(Z, y, scale, lam, minus)[0]) / (2 * h)
        errors.append(abs(numeric - analytic[i]))
    assert max(errors) <= 1e-7, max(errors)
    return {"maximum_central_difference_absolute_error": max(errors), "coordinates_checked": len(q),
            "equivalence": coordinate_equivalence(X, y, mean, scale, lam, q)}


def deadline(start, seconds):
    if time.perf_counter() - start >= seconds:
        raise TimeoutError("fixed experiment budget exhausted; no automatic expansion or test")
