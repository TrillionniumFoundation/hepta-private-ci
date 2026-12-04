"""Independent read-only replay: binary64 bit decomposition, no producer imports."""
import os
for _variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_variable] = "1"
import hashlib
import io
import json
from fractions import Fraction
from pathlib import Path
import sys
import time
import numpy as np

START, CPU_START = time.perf_counter(), time.process_time()
ROOT = Path(sys.argv[1])
PLAN_SHA, RESULT_SHA = sys.argv[2:4]
UNIT = 2 ** 1074
FILES = {}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_file(pin):
    raw = Path(pin["path"]).read_bytes()
    assert digest(raw) == pin["sha256"] and ("bytes" not in pin or len(raw) == pin["bytes"])
    FILES[pin["path"]] = {"bytes": len(raw), "sha256": digest(raw)}
    return raw


def manifest(array):
    return {"shape": list(array.shape), "dtype_str": array.dtype.str,
            "bytes": array.nbytes, "sha256": digest(array.tobytes(order="C"))}


def rational(numerator, denominator=UNIT):
    number = Fraction(numerator, denominator)
    return {"numerator": str(number.numerator), "denominator": str(number.denominator)}


def decode(scores):
    bits = scores.astype("<f8", copy=False).view("<u8").tolist()
    centered, margins, scales = [], [], []
    for raw_row in bits:
        values = []
        for raw in raw_row:
            sign, exponent, fraction = raw >> 63, (raw >> 52) & 2047, raw & ((1 << 52) - 1)
            assert exponent != 2047
            magnitude = fraction if exponent == 0 else ((1 << 52) + fraction) << (exponent - 1)
            values.append(-magnitude if sign else magnitude)
        translated = [value - values[11] for value in values]
        top = sorted(values, reverse=True)
        centered.append(translated)
        margins.append(top[0] - top[1])
        scales.append(max(UNIT, max(abs(value) for value in translated)))
    return centered, margins, scales


def audit_comparison(record, scores, probabilities, exact):
    candidate, baseline = record["candidate"], record["baseline"]
    d = 10 ** (10 if candidate.endswith("f64") else 4)
    assert record["threshold"] == rational(1, d)
    a, b = exact[candidate], exact[baseline]
    p, q = np.argmax(scores[candidate], axis=1), np.argmax(scores[baseline], axis=1)
    ep = np.abs(probabilities[candidate].astype(np.float64) - probabilities[baseline].astype(np.float64)).max(1)
    emax = 0
    nmax, dmax = 0, UNIT
    minimum_slack = None
    certified = logit_failures = failures = 0
    examples = []
    for i in range(len(p)):
        error = max(abs(a[0][i][j] - b[0][i][j]) for j in range(12))
        emax = max(emax, error)
        if error * dmax > nmax * b[2][i]:
            nmax, dmax = error, b[2][i]
        slack = b[1][i] - 2 * error
        minimum_slack = slack if minimum_slack is None else min(minimum_slack, slack)
        certified += int(slack > 0)
        logit_failures += int(error * d > b[2][i])
        assert p[i] == max(range(12), key=a[0][i].__getitem__)
        assert q[i] == max(range(12), key=b[0][i].__getitem__)
        bad = p[i] != q[i] or error * d > b[2][i] or ep[i] > 1 / d
        if bad:
            failures += 1
            if len(examples) < 128:
                examples.append({"row_index": i, "baseline_class": int(q[i]), "candidate_class": int(p[i]),
                    "error": rational(error), "baseline_margin": rational(b[1][i]),
                    "normalized_error": rational(error, b[2][i]), "probability_absolute_error": float(ep[i])})
    expected = {"candidate": candidate, "baseline": baseline, "rows": len(p), "threshold": rational(1, d),
        "argmax_disagreements": int(np.count_nonzero(p != q)), "margin_certified_rows": certified,
        "margin_inconclusive_rows": len(p) - certified, "baseline_tied_rows": b[1].count(0),
        "maximum_centered_absolute_error": rational(emax),
        "maximum_row_normalized_error": rational(nmax, dmax), "minimum_baseline_margin": rational(min(b[1])),
        "minimum_margin_minus_2error": rational(minimum_slack),
        "maximum_probability_absolute_error": float(ep.max()),
        "centered_logit_threshold_failed_rows": logit_failures,
        "probability_threshold_failed_rows": int(np.count_nonzero(ep > 1 / d)), "failed_rows": failures,
        "passed": failures == 0, "counterexamples": examples,
        "counterexamples_truncated": failures > len(examples)}
    assert expected == record, (candidate, baseline, {k: (expected[k], record[k]) for k in expected if expected[k] != record[k]})


plan = json.loads(read_file({"path": str(ROOT / "PLAN.json"), "sha256": PLAN_SHA}))
result = json.loads(read_file({"path": str(ROOT / "RESULT.json"), "sha256": RESULT_SHA}))
assert result["plan_sha256"] == PLAN_SHA and result["heads"] == len(result["rows"]) == 108
assert result["executed_sources"] == plan["executed_sources"]
for name, sha in plan["executed_sources"].items():
    assert digest((ROOT / name).read_bytes()) == sha
for path, pin in result["read_files"].items():
    read_file({"path": path, **pin})

paths = ("full64", "contrast11_f64", "contrast32_f64", "full32",
         "contrast11_cast_after", "contrast32_cast_after", "contrast11_subtract_after", "contrast32_subtract_after")
expected_pairs = [(name, "full64") for name in paths[1:3]] + [("full32", "full64")] + [
    (name, baseline) for name in paths[4:] for baseline in ("full32", "full64")]
comparisons = tensor_hashes = total_rows = certified_rows = inconclusive_rows = disagreement_rows = 0
failed_comparisons = 0
for index, head in enumerate(result["rows"]):
    assert time.perf_counter() - START < 180
    with np.load(io.BytesIO(read_file(head["source_archive"])), allow_pickle=False) as source:
        W, b = source[head["candidate_id"] + "_W"], source[head["candidate_id"] + "_b"]
    assert manifest(W) == head["source_weight"] and manifest(b) == head["source_bias"]
    with np.load(io.BytesIO(read_file(head["compiled_archive"])), allow_pickle=False) as archive:
        materialized = {name: archive[name] for name in archive.files}
    independently_compiled = {"W64": W, "b64": b, "W32": W.astype("float32"), "b32": b.astype("float32")}
    for suffix in ("f64", "cast_after", "subtract_after"):
        weight = W.astype("float32") if suffix == "subtract_after" else W
        bias = b.astype("float32") if suffix == "subtract_after" else b
        C = np.subtract(weight[:, :-1], weight[:, [-1]])
        beta = np.subtract(bias[:-1], bias[-1])
        if suffix == "cast_after":
            C, beta = C.astype("float32"), beta.astype("float32")
        beta12 = np.zeros(12, dtype=C.dtype)
        beta12[:11] = beta
        independently_compiled["beta_" + suffix] = beta12
        for width in (11, 32):
            projection = np.zeros((W.shape[0], width), dtype=C.dtype)
            projection[:, :11] = C
            readout = np.zeros((width, 12), dtype=C.dtype)
            for j in range(11):
                readout[j, j] = 1
            independently_compiled[f"C{width}_" + suffix] = projection
            independently_compiled[f"R{width}_" + suffix] = readout
    for name, value in independently_compiled.items():
        assert manifest(value) == manifest(materialized[name]) == head["compiled_arrays"][name]
    assert set(independently_compiled) == set(materialized)
    for split in head["splits"]:
        pin = head["feature_pins"][split["split"]]
        assert "labels" not in pin.get("key", "").lower()
        X = np.load(io.BytesIO(read_file(pin)), allow_pickle=False)
        assert manifest(X) == pin["payload"] and X.shape == (split["rows"], head["dimension"])
        X32 = X.astype("float32")
        scores = {"full64": X @ materialized["W64"] + materialized["b64"],
                  "full32": X32 @ materialized["W32"] + materialized["b32"]}
        for suffix in ("f64", "cast_after", "subtract_after"):
            features = X if suffix == "f64" else X32
            for width in (11, 32):
                latent = features @ materialized[f"C{width}_" + suffix]
                scores[f"contrast{width}_" + suffix] = latent @ materialized[f"R{width}_" + suffix] + materialized["beta_" + suffix]
        probabilities = {}
        for name, score in scores.items():
            exponents = np.exp(np.subtract(score, score.max(1)[:, None]))
            probabilities[name] = exponents / exponents.sum(1)[:, None]
            assert manifest(score) == split["scores"][name]
            assert manifest(probabilities[name]) == split["probabilities"][name]
            tensor_hashes += 2
        if split["split"] == "test":
            with np.load(io.BytesIO(read_file(head["source_test_score_archive"])), allow_pickle=False) as archive:
                assert manifest(archive[head["source_test_score_key"]]) == manifest(scores["full64"])
        exact = {name: decode(scores[name]) for name in paths}
        assert [(c["candidate"], c["baseline"]) for c in split["comparisons"]] == expected_pairs
        for comparison in split["comparisons"]:
            audit_comparison(comparison, scores, probabilities, exact)
            comparisons += 1
            total_rows += comparison["rows"]
            certified_rows += comparison["margin_certified_rows"]
            inconclusive_rows += comparison["margin_inconclusive_rows"]
            disagreement_rows += comparison["argmax_disagreements"]
            failed_comparisons += not comparison["passed"]
    if index % 12 == 11:
        print(json.dumps({"phase": "independent_replay", "heads": index + 1,
                          "wall_seconds": time.perf_counter() - START}), flush=True)

assert comparisons == result["comparisons"] == 3564 and tensor_hashes == 5184
assert total_rows == result["comparison_row_count"] == 3171960
assert certified_rows == result["margin_certified_rows"] and inconclusive_rows == result["margin_inconclusive_rows"]
assert disagreement_rows == result["argmax_disagreements"] and failed_comparisons == result["failed_comparisons"]
assert result["passed"] == (failed_comparisons == 0)
assert time.perf_counter() - START < 180
audit = {"schema": "native_contrast_independent_replay_v1", "passed": True,
    "qualification_passed": result["passed"], "plan_sha256": PLAN_SHA, "result_sha256": RESULT_SHA,
    "executed_audit_source_sha256": digest(Path(__file__).read_bytes()), "heads": 108,
    "head_split_endpoints": 324, "comparisons_recomputed": comparisons,
    "score_probability_tensor_hashes_replayed": tensor_hashes, "comparison_rows": total_rows,
    "exact_margin_certified_rows": certified_rows, "margin_inconclusive_rows": inconclusive_rows,
    "observed_argmax_disagreements": disagreement_rows, "failed_comparisons": failed_comparisons,
    "unique_files_reverified": len(FILES), "read_files": FILES,
    "arithmetic": "independent IEEE754 binary64 bit decomposition, exact integer margins and rational ratios",
    "labels_arrays_read": 0, "encoder_calls": 0, "fit_calls": 0, "gradient_calls": 0,
    "wall_seconds_before_serialization": time.perf_counter() - START,
    "cpu_seconds_before_serialization": time.process_time() - CPU_START,
    "universal_floating_point_proof": False, "production_admission": False}
raw = (json.dumps(audit, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
target = ROOT / "INDEPENDENT_REPLAY.json"
with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
    stream.write(raw)
    stream.flush()
    os.fsync(stream.fileno())
print(json.dumps({"phase": "audit_terminal", "status": "succeeded", "result": {
    "path": str(target), "sha256": digest(raw), "bytes": len(raw)}, "qualification_passed": result["passed"],
    "wall_seconds": time.perf_counter() - START}), flush=True)
