"""Fixed affine compiler and exact observed-score dyadic comparisons."""
import os
for _variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_variable] = "1"
import hashlib
import io
import json
import math
from pathlib import Path
import time
import numpy as np

READS = {}
UNIT = 1 << 1074
PATHS = ("full64", "contrast11_f64", "contrast32_f64", "full32",
         "contrast11_cast_after", "contrast32_cast_after",
         "contrast11_subtract_after", "contrast32_subtract_after")
PAIRS = [(name, "full64") for name in PATHS[1:3]] + [("full32", "full64")] + [
    (name, baseline) for name in PATHS[4:] for baseline in ("full32", "full64")]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def write_new(path, raw):
    path = Path(path)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def checked_bytes(pin):
    raw = Path(pin["path"]).read_bytes()
    assert sha(raw) == pin["sha256"], pin["path"]
    assert "bytes" not in pin or len(raw) == pin["bytes"]
    READS[pin["path"]] = {"bytes": len(raw), "sha256": sha(raw)}
    return raw


def checked_json(pin):
    return json.loads(checked_bytes(pin))


def load_feature(pin):
    assert "labels" not in pin.get("key", "").lower()
    array = np.load(io.BytesIO(checked_bytes(pin)), allow_pickle=False)
    assert array.dtype == np.float64 and array.ndim == 2 and np.isfinite(array).all()
    assert array_manifest(array) == pin["payload"]
    return array


def array_manifest(array):
    return {"shape": list(array.shape), "dtype_str": array.dtype.str,
            "bytes": array.nbytes, "sha256": sha(array.tobytes(order="C"))}


def load_plan(root, expected):
    plan = checked_json({"path": str(root / "PLAN.json"), "sha256": expected})
    for name, digest in plan["executed_sources"].items():
        assert sha((root / name).read_bytes()) == digest, name
    assert sha((root / "PLAN.md").read_bytes()) == plan["narrative_sha256"]
    assert sha((root / "PRIOR_WORK.md").read_bytes()) == plan["prior_work_sha256"]
    return plan


def deadline(start, cap):
    if time.perf_counter() - start >= cap:
        raise TimeoutError("fixed materialization budget exhausted")


def compile_head(W, b):
    assert W.dtype == b.dtype == np.float64 and W.shape[1] == b.size == 12
    W32, b32 = W.astype(np.float32), b.astype(np.float32)
    arrays = {"W64": W, "b64": b, "W32": W32, "b32": b32}
    for name, C, beta in (
        ("f64", W[:, :11] - W[:, 11:12], b[:11] - b[11]),
        ("cast_after", (W[:, :11] - W[:, 11:12]).astype(np.float32),
         (b[:11] - b[11]).astype(np.float32)),
        ("subtract_after", W32[:, :11] - W32[:, 11:12], b32[:11] - b32[11])):
        arrays["C11_" + name] = C
        arrays["C32_" + name] = np.pad(C, ((0, 0), (0, 21)))
        arrays["beta_" + name] = np.concatenate((beta, np.zeros(1, dtype=C.dtype)))
        arrays["R11_" + name] = np.eye(11, 12, dtype=C.dtype)
        arrays["R32_" + name] = np.pad(arrays["R11_" + name], ((0, 21), (0, 0)))
    return arrays


def applications(X, arrays):
    X32 = X.astype(np.float32)
    scores = {"full64": X @ arrays["W64"] + arrays["b64"],
              "full32": X32 @ arrays["W32"] + arrays["b32"]}
    for name in ("f64", "cast_after", "subtract_after"):
        features = X if name == "f64" else X32
        for width in (11, 32):
            score = (features @ arrays[f"C{width}_" + name]) @ arrays[f"R{width}_" + name]
            scores[f"contrast{width}_" + name] = score + arrays["beta_" + name]
    probabilities = {}
    for name in PATHS:
        score = scores[name]
        assert np.isfinite(score).all() and score.shape == (len(X), 12)
        exponent = np.exp(score - score.max(axis=1, keepdims=True))
        probabilities[name] = exponent / exponent.sum(axis=1, keepdims=True)
        assert probabilities[name].dtype == score.dtype and np.isfinite(probabilities[name]).all()
    return scores, probabilities


def rational(numerator, denominator=UNIT):
    divisor = math.gcd(numerator, denominator)
    return {"numerator": str(numerator // divisor), "denominator": str(denominator // divisor)}


def exact_trace(scores):
    centered, margins, denominators = [], [], []
    for row in scores.tolist():
        integers = []
        for value in row:
            numerator, denominator = value.as_integer_ratio()
            integers.append(numerator << (1074 - (denominator.bit_length() - 1)))
        last = integers[-1]
        row_center = [value - last for value in integers]
        ordered = sorted(integers)
        centered.append(row_center)
        margins.append(ordered[-1] - ordered[-2])
        denominators.append(max(UNIT, max(map(abs, row_center))))
    return centered, margins, denominators


def compare(candidate, baseline, probabilities, traces, threshold_denominator):
    A, B = traces[candidate], traces[baseline]
    candidate_prediction = np.asarray([max(range(12), key=row.__getitem__) for row in A[0]])
    baseline_prediction = np.asarray([max(range(12), key=row.__getitem__) for row in B[0]])
    probability_error = np.max(np.abs(probabilities[candidate].astype(np.float64)
                                      - probabilities[baseline].astype(np.float64)), axis=1)
    max_error = max_ratio_n = 0
    max_ratio_d = UNIT
    min_slack = None
    certified = exact_error_failed = 0
    affected = []
    failed_rows = 0
    for i, (a, b, margin, normalizer) in enumerate(zip(A[0], B[0], B[1], B[2])):
        error = max(abs(left - right) for left, right in zip(a, b))
        max_error = max(max_error, error)
        if error * max_ratio_d > max_ratio_n * normalizer:
            max_ratio_n, max_ratio_d = error, normalizer
        slack = margin - 2 * error
        min_slack = slack if min_slack is None else min(min_slack, slack)
        certified += slack > 0
        bad_exact = error * threshold_denominator > normalizer
        exact_error_failed += bad_exact
        bad = bool(bad_exact or candidate_prediction[i] != baseline_prediction[i]
                   or probability_error[i] > 1 / threshold_denominator)
        if bad:
            failed_rows += 1
            if len(affected) < 128:
                affected.append({"row_index": i, "baseline_class": int(baseline_prediction[i]),
                    "candidate_class": int(candidate_prediction[i]), "error": rational(error),
                    "baseline_margin": rational(margin), "normalized_error": rational(error, normalizer),
                    "probability_absolute_error": float(probability_error[i])})
    disagreements = int(np.sum(candidate_prediction != baseline_prediction))
    probability_failed = int(np.sum(probability_error > 1 / threshold_denominator))
    return {"candidate": candidate, "baseline": baseline, "rows": len(A[0]),
        "threshold": rational(1, threshold_denominator), "argmax_disagreements": disagreements,
        "margin_certified_rows": int(certified), "margin_inconclusive_rows": len(A[0]) - int(certified),
        "baseline_tied_rows": sum(margin == 0 for margin in B[1]),
        "maximum_centered_absolute_error": rational(max_error),
        "maximum_row_normalized_error": rational(max_ratio_n, max_ratio_d),
        "minimum_baseline_margin": rational(min(B[1])), "minimum_margin_minus_2error": rational(min_slack),
        "maximum_probability_absolute_error": float(probability_error.max()),
        "centered_logit_threshold_failed_rows": int(exact_error_failed),
        "probability_threshold_failed_rows": probability_failed, "failed_rows": failed_rows,
        "passed": disagreements == exact_error_failed == probability_failed == 0,
        "counterexamples": affected, "counterexamples_truncated": failed_rows > len(affected)}
