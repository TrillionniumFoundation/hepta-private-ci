"""Fit only a frozen historical HCSN feature readout; never rerun the body."""
import argparse
import csv
import hashlib
import io
import json
import math
import platform
from pathlib import Path
import struct
import time
import zipfile

import numpy as np


HERE = Path(__file__).resolve().parent
PROTOCOL_SHA256 = "d518346d6e335761bb87b5b7ba698856eaba731d202540745743b71e49bfc034"
OUTPUTS = ["RESULTS.json", "ROW_IDS.json", "READOUTS.npz", "CANDIDATE.f64le"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def finite(*arrays):
    require(all(np.isfinite(value).all() for value in arrays), "nonfinite arithmetic")


def fixture_labels(data, expected_count):
    require(data[:8] == b"HCSNI01\0", "fixture magic mismatch")
    count, steps, classes = struct.unpack(">III", data[8:20])
    offset = 20 + count * 8 * 5 * 4
    require((count, steps, classes) == (expected_count, 8, 10)
            and len(data) == offset + count, "fixture shape mismatch")
    labels = np.frombuffer(data, dtype=np.uint8, offset=offset)
    require(bool(np.all(labels < 10)), "invalid fixture label")
    return labels


def read_features(data, fixture, expected_ids):
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8"))))
    ids = np.array([int(row["sample"]) for row in rows], dtype=np.int64)
    labels = np.array([int(row["label"]) for row in rows], dtype=np.int64)
    require(ids.tolist() == expected_ids and len(set(ids)) == len(ids), "row ID mismatch")
    require(np.array_equal(labels, fixture[ids]), "retained and pinned labels disagree")
    features = np.array([[float(row[f"f{i}"]) for i in range(8)] for row in rows])
    saved_logits = np.array([[float(row[f"l{i}"]) for i in range(10)] for row in rows])
    saved_ce = np.array([float(row["ce"]) for row in rows])
    saved_predictions = np.array([int(row["prediction"]) for row in rows])
    finite(features, saved_logits, saved_ce)
    return np.column_stack((features, np.ones(len(rows)))), labels, {
        "ids": ids.tolist(), "logits": saved_logits,
        "ce": saved_ce, "predictions": saved_predictions,
    }


def metrics(x, labels, weights, prior, ridge):
    logits = x @ weights
    shifted = logits - logits.max(axis=1, keepdims=True)
    ce = np.log(np.exp(shifted).sum(axis=1)) - shifted[np.arange(len(labels)), labels]
    predictions = logits.argmax(axis=1)
    squared = float(np.sum((logits - np.eye(10)[labels])**2))
    penalty = float(ridge * np.sum((weights - prior)**2))
    finite(logits, ce, squared, penalty)
    return {
        "rows": len(labels), "mean_ce": float(ce.mean()),
        "correct": int(np.sum(predictions == labels)),
        "accuracy": float(np.mean(predictions == labels)),
        "squared_data_loss_sum": squared, "squared_data_loss_per_row": squared / len(labels),
        "prior_penalty": penalty, "regularized_squared_objective": squared + penalty,
    }, logits, ce, predictions


def timed_batch(x, target, prior, ridge):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    augmented_x = np.vstack((x, math.sqrt(ridge) * np.eye(x.shape[1])))
    augmented_y = np.vstack((target, math.sqrt(ridge) * prior))
    weights, _, rank, singular = np.linalg.lstsq(augmented_x, augmented_y, rcond=None)
    timing = {"wall_seconds": (time.perf_counter_ns() - wall) / 1e9,
              "cpu_seconds": (time.process_time_ns() - cpu) / 1e9}
    return weights, timing, int(rank), singular


def timed_stream(x, target, prior, ridge):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    weights, covariance = prior.copy(), np.eye(x.shape[1]) / ridge
    smallest_denominator = math.inf
    for row, label in zip(x, target, strict=True):
        projected = covariance @ row
        denominator = 1 + row @ projected
        require(math.isfinite(denominator) and denominator > 0, "invalid RLS denominator")
        gain = projected / denominator
        weights += np.outer(gain, label - row @ weights)
        covariance -= np.outer(gain, projected)
        finite(weights, covariance)
        smallest_denominator = min(smallest_denominator, float(denominator))
    timing = {"wall_seconds": (time.perf_counter_ns() - wall) / 1e9,
              "cpu_seconds": (time.process_time_ns() - cpu) / 1e9}
    return weights, covariance, timing, smallest_denominator


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=HERE.parent / "reflected_comparison_20261221/RAW_RESULTS.zip")
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    require(not any((args.out / name).exists() for name in OUTPUTS), "use a fresh output directory")
    protocol_bytes = (HERE / "PROTOCOL.json").read_bytes()
    require(sha(protocol_bytes) == PROTOCOL_SHA256, "sealed protocol changed")
    protocol = json.loads(protocol_bytes)
    archive_bytes = args.archive.read_bytes()
    require(sha(archive_bytes) == protocol["archive_sha256"], "archive identity mismatch")
    identities = {}
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        blobs = {}
        for role, name in protocol["members"].items():
            blobs[role] = archive.read(name)
            identities[role] = {"member": name, "bytes": len(blobs[role]), "sha256": sha(blobs[role])}
        for name in ["tools/hcsn/reflected_network_20261221/network.rs",
                     "tools/hcsn/reflected_network_20261221/data.rs",
                     "tools/hcsn/reflected_comparison_20261221/records.rs",
                     "tools/hcsn/reflected_comparison_20261221/EXECUTION_PROTOCOL.json"]:
            source = archive.read("provenance/source/" + name)
            identities[name] = {"member": "provenance/source/" + name, "bytes": len(source), "sha256": sha(source)}
    for role, expected in protocol["pinned_input_sha256"].items():
        require(sha(blobs[role]) == expected, "pinned input identity mismatch: " + role)
    initial_bytes = blobs["initializer"]
    require(initial_bytes == blobs["pinned_initializer"] and len(initial_bytes) == 166 * 8,
            "initializer identity/shape mismatch")
    raw = np.frombuffer(initial_bytes, dtype="<f8")
    finite(raw)
    prior = raw[76:].reshape(9, 10).copy()
    fit, fit_y, fit_saved = read_features(blobs["fit_features"], fixture_labels(blobs["fit_input"], 5999),
                                         [(37 * i + 17) % 1000 for i in range(256)])
    ridge = protocol["objective"]["lambda"]
    target = np.eye(10)[fit_y]
    batch, batch_time, rank, singular = timed_batch(fit, target, prior, ridge)
    stream, covariance, stream_time, min_denominator = timed_stream(fit, target, prior, ridge)
    finite(batch, stream, covariance)
    # Development arrays are decoded only after both fitting methods finish.
    development, development_y, dev_saved = read_features(
        blobs["development_features"], fixture_labels(blobs["development_input"], 1495), list(range(1495)))
    checks, results = {}, {}
    gram, rhs = fit.T @ fit + ridge * np.eye(9), fit.T @ target + ridge * prior
    tolerances = protocol["required_validation"]
    for name, weights in [("baseline", prior), ("batch", batch), ("stream", stream)]:
        results[name] = {}
        for split, x, labels, saved in [("fit", fit, fit_y, fit_saved),
                                         ("development", development, development_y, dev_saved)]:
            measured, logits, ce, predictions = metrics(x, labels, weights, prior, ridge)
            results[name][split] = measured
            if name == "baseline":
                error = float(np.max(np.abs(logits - saved["logits"])))
                checks[split + "_baseline_logit_max_abs_error"] = error
                checks[split + "_baseline_ce_max_abs_error"] = float(np.max(np.abs(ce - saved["ce"])))
                require(error <= tolerances["saved_baseline_logit_absolute_tolerance"], "baseline logits disagree")
                require(np.array_equal(predictions, saved["predictions"]), "baseline predictions disagree")
        residual = gram @ weights - rhs
        results[name]["normal_equation_max_abs_residual"] = float(np.max(np.abs(residual)))
        results[name]["normal_equation_scaled_residual"] = float(np.max(np.abs(residual)) / (1 + np.max(np.abs(rhs))))
        if name != "baseline":
            require(results[name]["normal_equation_scaled_residual"] <= tolerances["normal_equation_scaled_residual_tolerance"],
                    "normal-equation stationarity failed")
    difference = float(np.max(np.abs(batch - stream)))
    scaled_difference = difference / (1 + float(np.max(np.abs(batch))))
    objective0 = results["baseline"]["fit"]["regularized_squared_objective"]
    objective_batch = results["batch"]["fit"]["regularized_squared_objective"]
    objective_stream = results["stream"]["fit"]["regularized_squared_objective"]
    relative_objective = abs(objective_batch - objective_stream) / (1 + abs(objective_batch))
    require(scaled_difference <= tolerances["batch_stream_scaled_parameter_tolerance"], "batch/stream parameters disagree")
    require(relative_objective <= tolerances["batch_stream_relative_objective_tolerance"], "batch/stream objectives disagree")
    require(max(objective_batch, objective_stream) <= objective0 + tolerances["objective_nonincrease_relative_tolerance"] * (1 + abs(objective0)),
            "regularized fit objective increased")
    delta = prior - batch
    checks.update({"batch_stream_max_abs_parameter_difference": difference,
                   "batch_stream_scaled_parameter_difference": scaled_difference,
                   "batch_stream_relative_objective_difference": relative_objective,
                   "quadratic_objective_identity_residual": float(objective0 - objective_batch - np.sum(delta * (gram @ delta))),
                   "gram_min_eigenvalue": float(np.linalg.eigvalsh(gram).min()),
                   "augmented_rank": rank, "augmented_singular_values": singular.tolist(),
                   "rls_minimum_denominator": min_denominator,
                   "rls_inverse_scaled_residual": float(np.max(np.abs(gram @ covariance - np.eye(9)))),
                   "rls_covariance_symmetry_error": float(np.max(np.abs(covariance - covariance.T)))})
    candidate = initial_bytes[:608] + batch.astype("<f8").tobytes()
    require(len(candidate) == 166 * 8 and candidate[:608] == initial_bytes[:608], "body bytes changed")
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "CANDIDATE.f64le").write_bytes(candidate)
    (args.out / "ROW_IDS.json").write_text(json.dumps({"fit": fit_saved["ids"], "development": dev_saved["ids"]}) + "\n")
    np.savez(args.out / "READOUTS.npz", baseline=prior, batch=batch, stream=stream, stream_covariance=covariance)
    receipt = {
        "schema": "hepta.hcsn.frozen-readout-ridge-rls.results.v1", "date": protocol["date"],
        "passed": True, "protocol_sha256": PROTOCOL_SHA256, "script_sha256": sha(Path(__file__).read_bytes()),
        "archive_sha256": sha(archive_bytes), "inputs_and_original_sources": identities,
        "environment": {"python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform()},
        "parameter_scope": protocol["parameter_scope"], "body_prefix_sha256": sha(initial_bytes[:608]),
        "body_bytes_unchanged": True, "methods": results, "checks": checks,
        "timing": {"batch": batch_time, "stream": stream_time, "scope": protocol["timing"],
                   "stream_includes_per_iterate_finiteness_guards": True,
                   "first_call_library_initialization_may_be_included": True},
        "work": {"body_forwards": 0, "body_vjps": 0, "batch_solves": 1, "rls_updates": len(fit_y),
                 "hyperparameter_searches": 0, "development_updates": 0},
        "development_objective_scope": "Squared-data diagnostic plus the same prior penalty; never optimized or used for selection",
        "artifacts": {name: {"bytes": (args.out / name).stat().st_size, "sha256": sha((args.out / name).read_bytes())}
                      for name in OUTPUTS if name != "RESULTS.json"},
        "limitations": protocol["not_claimed"],
    }
    serialized = json.dumps(receipt, indent=2, allow_nan=False) + "\n"
    (args.out / "RESULTS.json").write_text(serialized)
    print(json.dumps({"passed": True, "methods": results, "checks": checks, "timing": {"batch": batch_time, "stream": stream_time}}, allow_nan=False))


if __name__ == "__main__":
    main()
