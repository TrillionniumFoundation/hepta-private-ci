"""Recompute saved-v3 CE and regression diagnostics without any model call."""
import time
START_WALL, START_CPU = time.perf_counter(), time.process_time()
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import sys
import zipfile

for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
import numpy as np
from exact_gram import F, Gram, interval

ARCHIVE_SHA = "f603c43fc9ba102dba7add4e27a7cb80ec8ec4b3a2574c4235fee5ecaeaaff73"
OUTPUT_CREATED = False
COUNTERS = {name: 0 for name in (
    "model_forward_examples", "body_derivative_calls", "new_model_checkpoints",
    "new_head_target_direction_solves", "offline_ols_problems",
    "offline_positive_gain_qp_problems", "offline_active_set_cases",
    "offline_active_cases_reusing_ols", "numpy_linear_solve_calls",
    "numpy_symmetric_eigenvalue_calls", "exact_rational_ldl_factorizations",
    "exact_rational_quadratic_evaluations", "saved_logit_softmax_batches",
    "saved_logit_examples")}


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


class Archive:
    def __init__(self, path):
        blob = path.read_bytes()
        if sha(blob) != ARCHIVE_SHA or len(blob) != 1769490:
            raise ValueError("wrong frozen v3 parent ZIP")
        self.z = zipfile.ZipFile(io.BytesIO(blob))
        if len(self.z.namelist()) != len(set(self.z.namelist())):
            raise ValueError("duplicate ZIP member")
        self.members = {}

    def read(self, name):
        value = self.z.read(name)
        self.members[name] = {"sha256": sha(value), "bytes": len(value)}
        return value

    def json(self, name):
        return json.loads(self.read(name))

    def features(self, name):
        rows = list(csv.reader(io.StringIO(self.read(name).decode())))
        expected = ["sample", "label"] + [f"f{i}" for i in range(8)] + [f"l{i}" for i in range(10)]
        if rows[0] != expected:
            raise ValueError("unexpected saved feature header")
        values = np.asarray(rows[1:], dtype=np.float64)
        if values.shape != (256, 20) or not np.isfinite(values).all():
            raise ValueError("invalid saved feature matrix")
        return values


def probabilities(logits, labels):
    COUNTERS["saved_logit_softmax_batches"] += 1
    COUNTERS["saved_logit_examples"] += len(logits)
    shifted = logits - np.max(logits, axis=1, keepdims=True)
    logs = shifted - np.log(np.exp(shifted).sum(axis=1, keepdims=True))
    return np.exp(logs), logs, -logs[np.arange(len(labels)), labels]


def ce_diagnostic(base, free, delta, target, W, scale, baseline_softmax):
    if not np.array_equal(base[:, :2], free[:, :2]):
        raise ValueError("candidate sample/label order differs from baseline")
    labels, l0 = base[:, 1].astype(int), base[:, 10:]
    p0, _, loss0 = baseline_softmax
    target_logits = l0 + (scale * delta) @ W
    pt, logpt, losst = probabilities(target_logits, labels)
    pf, logpf, lossf = probabilities(free[:, 10:], labels)
    error = free[:, 10:] - target_logits
    linear = np.sum(pt * error, axis=1) - error[np.arange(256), labels]
    kl = np.sum(pt * (logpt - logpf), axis=1)
    identity = lossf - loss0 - (losst - loss0 + linear + kl)
    oscillation = np.ptp(error, axis=1)
    assert np.max(np.abs(identity)) <= 2e-12
    assert np.min(kl) >= -2e-12 and np.max(kl - oscillation**2 / 8) <= 2e-12
    feature_actual, feature_target = free[:, 2:10] - base[:, 2:10], scale * delta
    feature_error = feature_actual - feature_target
    d = np.asarray(target["uncapped_directions"])
    alpha = scale * np.asarray(target["per_example_cap"]) * np.asarray(target["per_example_beta"])
    dW = d @ W
    descent = alpha * ((1 - alpha / 4) * np.sum(dW**2, axis=1) + np.sum(d*d, axis=1))
    residual = -p0.copy()
    residual[np.arange(256), labels] += 1
    solve_error = d @ (W @ W.T + np.eye(8)) - residual @ W.T
    solve_term = alpha * np.sum(solve_error * d, axis=1)
    g0_logits = -residual
    head_identity = error - feature_error @ W
    record = {
        "scale": scale, "target_mean_ce_change": float(np.mean(losst - loss0)),
        "mean_descent_bound_D_alpha": float(np.mean(descent)),
        "mean_head_solve_residual_correction": float(np.mean(solve_term)),
        "maximum_target_bound_violation": float(np.max(losst - loss0 + descent - solve_term)),
        "free_mean_ce_change": float(np.mean(lossf - loss0)),
        "linear_realization_term_mean": float(np.mean(linear)),
        "kl_remainder_mean": float(np.mean(kl)),
        "identity_maximum_absolute_error": float(np.max(np.abs(identity))),
        "head_reconstruction_error_max": float(np.max(np.abs(head_identity))),
        "free_correct": int(np.count_nonzero(np.argmax(free[:, 10:], axis=1) == labels)),
        "feature_displacement_cosine": float(np.sum(feature_actual * feature_target) /
                                           (np.linalg.norm(feature_actual) * np.linalg.norm(feature_target))),
        "feature_projection_onto_target_ratio": float(np.sum(feature_actual * feature_target) /
                                                     np.sum(feature_target**2)),
        "target_feature_rms": float(np.sqrt(np.mean(feature_target**2))),
        "actual_feature_rms": float(np.sqrt(np.mean(feature_actual**2))),
        "feature_error_rms": float(np.sqrt(np.mean(feature_error**2))),
        "feature_error_max": float(np.max(np.abs(feature_error))),
        "baseline_gradient_actual_logit_chord": float(np.mean(np.sum(
            g0_logits * (free[:, 10:] - l0), axis=1))),
        "baseline_gradient_target_logit_chord": float(np.mean(np.sum(
            g0_logits * (target_logits - l0), axis=1))),
        "per_example": [
            {"sample": int(base[i, 0]), "label": int(labels[i]),
             "target_ce_change": float(losst[i] - loss0[i]),
             "D_alpha": float(descent[i]), "solve_residual_term": float(solve_term[i]),
             "linear_realization": float(linear[i]), "kl": float(kl[i]),
             "kl_upper_bound": float(oscillation[i]**2 / 8),
             "free_ce_change": float(lossf[i] - loss0[i]),
             "target_to_free_ce_upper_bound": float(np.max(error[i]) - error[i, labels[i]])}
            for i in range(256)],
    }
    return record


def main(args):
    global OUTPUT_CREATED
    output = args.output.resolve()
    if output.exists() and any(output.iterdir()):
        raise ValueError("output must be new or empty; no overwrite of retained analysis")
    output.mkdir(parents=True, exist_ok=True)
    OUTPUT_CREATED = True
    archive = Archive(args.parent.resolve())
    prefix = "inverse_output/"
    raw = np.asarray(archive.json(prefix + "raw_parameters.json")["parameters"], dtype=np.float64)
    base = archive.features(prefix + "initial_fit_features.csv")
    target = archive.json(prefix + "round_0/FEATURE_TARGETS.json")
    delta_table = np.loadtxt(io.StringIO(archive.read(
        prefix + "round_0/reachable_feature_displacements.csv").decode()), delimiter=",")
    if delta_table.shape != (256, 9) or not np.array_equal(delta_table[:, 0], base[:, 0]):
        raise ValueError("reachable target sample order mismatch")
    if not np.array_equal(base[:, 0], (37 * np.arange(256) + 17) % 1000):
        raise ValueError("wrong fixed fit panel")
    W, delta = raw[76:156].reshape(8, 10), delta_table[:, 1:]
    labels = base[:, 1].astype(int)
    baseline_softmax = probabilities(base[:, 10:], labels)
    baseline_mean = float(np.mean(baseline_softmax[2]))
    assert abs(baseline_mean - target["baseline_mean_ce"]) < 1e-12
    archive.read("tools/hcsn/inverse_force_20261221/force_collocation.rs")
    results = {
        "schema": "hcsn.saved-v3.decomposition.v1",
        "scope": "post-hoc saved-statistics diagnostics; not a rerun, model candidate, or training result",
        "baseline_mean_ce": baseline_mean,
        "baseline_correct": int(np.count_nonzero(np.argmax(base[:, 10:], axis=1) == labels)),
        "rounding_assumptions": {
            "arithmetic": "standard rounded binary64 accumulation, no overflow; absolute subnormal term included",
            "object": "actual binary64 collocation row entries accumulated into the frozen Gram/RHS; rows are not individually retained",
            "excluded": "unknown ideal-real rows, continuous trajectories, model approximation and quality error",
            "dot_product_operation_bound": "n=2*M+2 with M=20480",
            "minimum_proof": "exact-rational shifted LDL and outward-rounded aggregate accumulation bounds",
        }, "candidates": [],
    }
    for index, scale in enumerate((1.0, .5, .25, .125)):
        path = prefix + f"round_0/candidate_{index}/"
        free = archive.features(path + "fit_features.csv")
        saved_candidate = archive.json(path + "CANDIDATE.json")
        collocation, regression = archive.json(path + "COLLOCATION.json"), archive.json(path + "REGRESSION.json")
        ce_started = time.perf_counter()
        ce = ce_diagnostic(base, free, delta, target, W, scale, baseline_softmax)
        assert abs(baseline_mean + ce["free_mean_ce_change"] - saved_candidate["fit"]["mean_ce"]) < 1e-12
        ce_seconds = time.perf_counter() - ce_started
        gram_started, cells, minimum_bounds = time.perf_counter(), [], []
        for upper in range(4):
            problem = Gram(collocation["gram"][upper], collocation["rhs"][upper],
                           collocation["y_square"][upper], collocation["rows"][upper], COUNTERS)
            stored = regression["cells"][upper]
            anchor = problem.residual_record(stored["raw_anchor_effective_coefficients"])
            fitted = problem.residual_record(stored["chosen"]["effective_coefficients"])
            coefficients, ols, bounds = problem.unconstrained()
            constrained = problem.constrained(coefficients)
            minimum_bounds.append(bounds)
            cells.append({"cell": upper + 4, "rows": collocation["rows"][upper],
                          "retained_anchor": anchor, "retained_native_ridge": fitted,
                          "new_offline_ols": ols, "new_offline_positive_gain_qp": constrained})
        key = "saved_aggregate_mse_exact_rational_evaluation"
        summary = {name: sum(cell[field][key] for cell in cells)
                   for name, field in (("anchor_mse_sum", "retained_anchor"),
                                       ("fitted_mse_sum", "retained_native_ridge"),
                                       ("new_ols_mse_sum", "new_offline_ols"))}
        summary["new_positive_gain_qp_mse_sum"] = sum(
            cell["new_offline_positive_gain_qp"]["chosen"][key] for cell in cells)
        summary["true_minimum_mse_sum_interval"] = interval(
            sum((bound[0] for bound in minimum_bounds), F(0)),
            sum((bound[1] for bound in minimum_bounds), F(0)))
        results["candidates"].append({
            "scale": scale, "ce": ce, "gram_summary": summary, "gram_cells": cells,
            "saved_forced_feature_max_error": collocation["max_target_feature_error"],
            "ce_analysis_wall_seconds": ce_seconds,
            "gram_diagnostic_wall_seconds": time.perf_counter() - gram_started})
    results["counters"] = COUNTERS.copy()
    results["counter_scope"] = (
        "new NumPy OLS/QP are additional offline regression solves; native v3 fitting and "
        "v4 zero-new-regression experiment remain separately counted in their frozen receipts")
    write(output / "RESULTS.json", results)
    sources = [Path(__file__).resolve(), Path(__file__).with_name("exact_gram.py").resolve()]
    receipt = {
        "schema": "hcsn.saved-v3.decomposition.receipt.v1", "completed": True,
        "input_parent_zip": {"path": str(args.parent.resolve()), "sha256": ARCHIVE_SHA, "bytes": 1769490},
        "read_members": archive.members,
        "source_sha256": {path.name: sha(path.read_bytes()) for path in sources},
        "result_sha256": sha((output / "RESULTS.json").read_bytes()),
        "counters": COUNTERS, "python": sys.version, "numpy": np.__version__,
        "platform": platform.platform(),
        "thread_limits": {name: os.environ[name] for name in (
            "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")},
        "wall_seconds_through_results_write": time.perf_counter() - START_WALL,
        "cpu_seconds_through_results_write": time.process_time() - START_CPU,
        "timing_excludes": "interpreter startup before timer, this receipt write and stdout",
        "not_inherited_free_work": "post-hoc analysis has its own cost; all v2/v3/v4 parent work remains separate",
    }
    write(output / "RECEIPT.json", receipt)
    print(json.dumps({"completed": True, "counters": COUNTERS,
                      "wall_seconds": receipt["wall_seconds_through_results_write"],
                      "cpu_seconds": receipt["cpu_seconds_through_results_write"]}, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--parent", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    try:
        main(arguments)
    except BaseException as error:
        if OUTPUT_CREATED:
            write(arguments.output / "INCOMPLETE.json", {
                "completed": False, "error_type": type(error).__name__, "error": str(error),
                "known_counters": COUNTERS, "wall_seconds": time.perf_counter() - START_WALL,
                "cpu_seconds": time.process_time() - START_CPU,
                "automatic_retry": False, "model_calls": 0})
        raise
