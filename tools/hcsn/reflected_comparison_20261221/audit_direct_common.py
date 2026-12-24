"""Read-only evidence helpers and counted saved-data algebra, never a model."""
import csv
import hashlib
import io
import json
from pathlib import Path

import numpy as np


def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


class Audit:
    def __init__(self, execution):
        self.execution = execution.resolve()
        self.inputs = {}
        self.cache = {}
        self.checks = []
        self.operations = {
            "model_forwards": 0, "body_vjp": 0, "body_jvp": 0,
            "new_model_finite_differences": 0, "training_updates": 0,
            "numpy_solve_calls": 0, "linear_rhs_attempted": 0,
            "linear_rhs_completed": 0, "numpy_eigvalsh_calls": 0,
            "ce_rows": 0, "softmax_rows": 0, "affine_head_rows": 0,
            "saved_ce_difference_arithmetic": 0,
        }
        self.solve_records = []

    def read(self, path):
        path = Path(path).resolve()
        key = str(path)
        if key not in self.cache:
            data = path.read_bytes()
            self.cache[key] = data
            self.inputs[key] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        return self.cache[key]

    def json(self, path):
        def invalid_constant(value):
            raise ValueError("nonfinite JSON constant: " + value)
        return json.loads(self.read(path), object_pairs_hook=unique_object,
                          parse_constant=invalid_constant)

    def csv(self, path):
        reader = csv.DictReader(io.StringIO(self.read(path).decode()))
        if reader.fieldnames is None or len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError("missing/duplicate CSV headers")
        rows = list(reader)
        if any(None in row or any(value is None for value in row.values()) for row in rows):
            raise ValueError("malformed CSV row")
        return rows

    def parameters(self, path):
        result = np.frombuffer(self.read(path), dtype="<f8").copy()
        if result.shape != (166,) or not np.isfinite(result).all():
            raise ValueError("expected finite166 little-endian parameters")
        return result

    def check(self, name, passed, detail=None):
        record = {"check": name, "passed": bool(passed)}
        if not passed and detail is not None:
            record["detail"] = detail
        self.checks.append(record)
        return bool(passed)

    def close(self, name, actual, expected, atol=2e-11, rtol=2e-10):
        left, right = np.asarray(actual, dtype=float), np.asarray(expected, dtype=float)
        shape_ok = left.shape == right.shape
        finite = bool(np.isfinite(left).all() and np.isfinite(right).all())
        if not shape_ok or not finite:
            return self.check(name, False, {"actual_shape": list(left.shape),
                "expected_shape": list(right.shape), "finite": finite})
        difference = np.abs(left-right)
        scaled = difference/(atol+rtol*np.abs(right))
        maximum = float(np.max(difference)) if difference.size else 0.0
        ratio = float(np.max(scaled)) if scaled.size else 0.0
        passed = ratio <= 1.0
        self.checks.append({"check": name, "passed": passed,
                            "maximum_absolute_error": maximum,
                            "maximum_tolerance_ratio": ratio})
        return passed

    def solve(self, matrix, rhs, name):
        n_rhs = 1 if rhs.ndim == 1 else rhs.shape[1]
        self.operations["numpy_solve_calls"] += 1
        self.operations["linear_rhs_attempted"] += n_rhs
        record = {"name": name, "dimension": len(matrix), "right_hand_sides": n_rhs,
                  "completed": False}
        self.solve_records.append(record)
        try:
            answer = np.linalg.solve(matrix, rhs)
        except np.linalg.LinAlgError as error:
            record["error"] = str(error)
            raise
        record["completed"] = bool(np.isfinite(answer).all())
        if not record["completed"]:
            raise ValueError("nonfinite independent linear solution")
        self.operations["linear_rhs_completed"] += n_rhs
        return answer

    def eigvalsh(self, matrix):
        self.operations["numpy_eigvalsh_calls"] += 1
        return np.linalg.eigvalsh(matrix)

    def ce(self, logits, labels):
        values = np.asarray(logits, dtype=float).reshape(-1, 10)
        labels = np.asarray(labels, dtype=int).reshape(-1)
        if len(values) != len(labels) or np.any((labels < 0) | (labels >= 10)) or not np.isfinite(values).all():
            raise ValueError("CE label/row mismatch")
        self.operations["ce_rows"] += len(values)
        maximum = values.max(axis=1)
        # Cancel the common logit offset before adding the small log-sum term.
        return np.log(np.exp(values-maximum[:, None]).sum(axis=1)) - (
            values[np.arange(len(values)), labels] - maximum
        )

    def softmax(self, logits):
        values = np.asarray(logits, dtype=float).reshape(-1, 10)
        self.operations["softmax_rows"] += len(values)
        exponential = np.exp(values-values.max(axis=1, keepdims=True))
        return exponential/exponential.sum(axis=1, keepdims=True)

    def head(self, features, weights, bias):
        values = np.asarray(features, dtype=float).reshape(-1, 8)
        self.operations["affine_head_rows"] += len(values)
        return values @ weights + bias

    def unchanged_inputs(self):
        for path, identity in self.inputs.items():
            data = Path(path).read_bytes()
            self.check("input_unchanged:" + path,
                       len(data) == identity["bytes"] and hashlib.sha256(data).hexdigest() == identity["sha256"])


def effective(parameters):
    indices = np.array([[24+u, 48+u, 52+4*u, 53+4*u, 54+4*u, 55+4*u,
                         36+2*u, 37+2*u] for u in range(4)])
    result = parameters[indices].copy()
    result[:, 6:] = np.logaddexp(0.0, result[:, 6:])
    return result


def prediction_arrays(rows):
    labels = np.array([int(row["label"]) for row in rows], dtype=int)
    samples = np.array([int(row["sample"]) for row in rows], dtype=int)
    features = np.array([[float(row[f"f{i}"]) for i in range(8)] for row in rows])
    logits = np.array([[float(row[f"l{i}"]) for i in range(10)] for row in rows])
    losses = np.array([float(row["ce"]) for row in rows])
    if np.any((labels < 0) | (labels >= 10)) or any(not np.isfinite(values).all()
            for values in (features, logits, losses)):
        raise ValueError("nonfinite predictions or out-of-domain labels")
    return samples, labels, features, logits, losses


def boolean(value):
    if value not in ("true", "false"):
        raise ValueError("invalid CSV boolean")
    return value == "true"
