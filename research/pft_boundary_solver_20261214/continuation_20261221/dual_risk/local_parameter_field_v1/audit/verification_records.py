"""Independent artifact bindings and bounded checks; no execution helpers."""
import hashlib
import json
import math
from pathlib import Path
import re
import numpy as np


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_record(value):
    a = np.asarray(value)
    return {"shape": list(a.shape), "dtype": str(a.dtype),
            "sha256": hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()}


def read_json(path):
    with Path(path).open(encoding="utf-8") as stream:
        result = json.load(stream)
    if not isinstance(result, dict):
        raise ValueError("expected a JSON object")
    return result


def relative_file(base, name):
    p = Path(name)
    if p.is_absolute() or ".." in p.parts:
        raise ValueError("artifact path is not contained")
    target = Path(base)/p
    if target.is_symlink() or not target.is_file():
        raise ValueError("artifact is absent or not regular: "+name)
    target.resolve().relative_to(Path(base).resolve())
    return target


def load_npz(path):
    with np.load(path, allow_pickle=False) as archive:
        return {key: archive[key].copy() for key in archive.files}


class Audit:
    def __init__(self):
        self.records = []

    def check(self, name, passed, detail=None):
        record = {"name": name, "passed": bool(passed)}
        if detail is not None:
            record["detail"] = detail
        self.records.append(record)
        return bool(passed)

    def require(self, name, passed, detail=None):
        if not self.check(name, passed, detail):
            raise ValueError("structural check failed: "+name)

    def equal(self, name, actual, expected):
        return self.check(name, actual == expected,
                          None if actual == expected else {"actual": actual, "expected": expected})

    def near(self, name, actual, expected, atol=5e-11, rtol=2e-12):
        a, b = np.asarray(actual, dtype=np.float64), np.asarray(expected, dtype=np.float64)
        valid = a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all()
        error = float(np.max(np.abs(a-b))) if valid and a.size else 0.0
        passed = bool(valid and np.all(np.abs(a-b) <= atol+rtol*np.abs(b)))
        return self.check(name, passed, {"max_abs_error": error,
            "atol": atol, "rtol": rtol, "scope": "numeric cross-check only; no scientific gate slack"})

    def shaped(self, name, a, shape, dtype):
        self.require(name+".shape_dtype", a.shape == shape and a.dtype == np.dtype(dtype),
                     {"shape": list(a.shape), "dtype": str(a.dtype)})
        if a.dtype.kind in "fiu":
            self.require(name+".finite", np.isfinite(a).all())

    def words(self, name, a, b):
        return self.check(name, a.shape == b.shape and a.dtype == b.dtype
                          and a.tobytes() == b.tobytes())

    def file(self, base, name, expected):
        path = relative_file(base, name)
        digest = expected if isinstance(expected, str) else expected["sha256"]
        self.require("file:"+name+":sha256", sha256(path) == digest)
        if isinstance(expected, dict) and "bytes" in expected:
            self.equal("file:"+name+":bytes", path.stat().st_size, expected["bytes"])
        return path

    def npz(self, base, receipt):
        path = self.file(base, receipt["path"], receipt)
        values = load_npz(path)
        self.require(receipt["path"]+":array_names", set(values) == set(receipt["arrays"]))
        for key, value in values.items():
            self.equal(receipt["path"]+":"+key+":raw_identity", array_record(value),
                       receipt["arrays"][key])
        return values

    def full_record(self, name, record, rows):
        self.equal(name+".shape", record["shape"], [rows, 50304])
        self.equal(name+".dtype", record["dtype"], "float32")
        self.check(name+".sha256", bool(re.fullmatch("[0-9a-f]{64}", record["sha256"])))

    def summary(self):
        return {"checks": len(self.records),
                "passed": sum(r["passed"] for r in self.records),
                "failed": [r["name"] for r in self.records if not r["passed"]],
                "all_checks_passed": all(r["passed"] for r in self.records)}


def safe_json(value):
    if isinstance(value, dict):
        return {str(k): safe_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe_json(v) for v in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": repr(value)}
    return value
