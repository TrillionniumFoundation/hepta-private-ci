"""Independent array/receipt checks. This module never imports Torch."""

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np


def file_hash(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class Audit:
    def __init__(self, scope):
        self.report = {"scope": scope, "checks": [], "limitations": []}

    def check(self, name, passed, category="raw-arithmetic", details=None):
        self.report["checks"].append({"name": name, "passed": bool(passed),
                                      "category": category, "details": details})
        return bool(passed)

    def equal(self, name, actual, expected, category="receipt-consistency"):
        return self.check(name, actual == expected, category,
                          {"recorded": actual, "recomputed": expected})

    def identity(self, root, protocol_path, summary):
        protocol = json.loads(protocol_path.read_text())
        self.equal("protocol_status", protocol["status"], "frozen", "identity")
        self.equal("protocol_sha256", summary["protocol_sha256"], file_hash(protocol_path), "identity")
        manifest_path = root / protocol["source_manifest"]
        manifest = json.loads(manifest_path.read_text())
        self.equal("source_manifest_sha256", summary["source_manifest_sha256"], file_hash(manifest_path), "identity")
        for entry in manifest["files"]:
            path = root / entry["path"]
            self.equal("source:" + entry["path"], file_hash(path), entry["sha256"], "identity")
            self.equal("source_bytes:" + entry["path"], path.stat().st_size, entry["bytes"], "identity")
        return protocol

    def finish(self, output):
        self.check("torch_not_imported", not any(name == "torch" or name.startswith("torch.")
                                                  for name in sys.modules), "execution-scope")
        self.report["record_integrity_passed"] = all(row["passed"] for row in self.report["checks"])
        self.report["verifier_numpy_version"] = np.__version__
        output.parent.mkdir(parents=True, exist_ok=True)
        temporary = Path(str(output) + ".tmp")
        temporary.write_text(json.dumps(self.report, indent=2, allow_nan=False) + "\n")
        temporary.replace(output)
        return self.report


def finite_nonnegative(value):
    return isinstance(value, (int, float)) and math.isfinite(value) and value >= 0


def error_record(actual, reference, tolerance):
    finite = bool(np.isfinite(actual).all() and np.isfinite(reference).all())
    error = np.abs(actual - reference)
    scaled = error / (tolerance["absolute"] + tolerance["relative"] * np.abs(reference))
    return {"maximum_absolute_error": float(error.max()) if finite else None,
            "maximum_scaled_error": float(scaled.max()) if finite else None,
            "finite": finite, "passed": bool(finite and np.all(scaled <= 1))}


def metric_record(scores, labels):
    scores = np.asarray(scores, dtype=np.float64)
    labels = np.asarray(labels)
    if (labels.ndim != 1 or not len(labels) or not np.issubdtype(labels.dtype, np.integer)
            or np.any(labels < 0) or np.any(labels >= 6)):
        raise ValueError("saved labels must be a nonempty one-dimensional integer vector in 0..5")
    labels = labels.astype(np.int64)
    if scores.shape != (len(labels), 6) or not np.isfinite(scores).all():
        raise ValueError("invalid saved classifier scores")
    prediction = scores.argmax(1)
    confusion = np.zeros((6, 6), dtype=np.int64)
    np.add.at(confusion, (labels, prediction), 1)
    denominator = confusion.sum(0) + confusion.sum(1)
    f1 = np.divide(2 * np.diag(confusion), denominator, out=np.zeros(6), where=denominator > 0)
    shifted = scores - scores.max(1, keepdims=True)
    ce = np.mean(np.log(np.exp(shifted).sum(1)) - shifted[np.arange(len(labels)), labels])
    return {"cross_entropy": float(ce), "accuracy": float((prediction == labels).mean()),
            "macro_f1": float(f1.mean()), "per_class_f1": f1.tolist(),
            "confusion": confusion.tolist(), "examples": len(labels)}
