"""Fit all preregistered heads and seal all selections before test is accessible."""
import time
START = time.perf_counter()
CPU_START = time.process_time()
import sys
from pathlib import Path
import io
import json
import platform
import readout_common as common
from readout_common import (K, checked_json, coordinate_ce, coordinate_equivalence, deadline,
    load_plan, metrics, normalized_error, read_array, sha, synthetic_gradient_check,
    write_json, write_new)
import numpy as np
import scipy
from scipy.optimize import minimize

ROOT = Path(sys.argv[1])
PLAN_SHA = sys.argv[2]
plan = load_plan(ROOT, PLAN_SHA)
np.seterr(over="raise", invalid="raise", divide="raise", under="ignore")
COUNTS = {"encoder_calls": 0, "encoder_backward": 0, "svd": 0, "eigh": 0,
          "ridge_candidates": 0, "lda_candidates": 0, "ce_candidates": 0,
          "optimizer_iterations": 0, "optimizer_function_gradient_evaluations": 0,
          "train_metric_affine_applications": 0, "validation_affine_applications": 0,
          "original_validation_affine_applications": 0, "raw_coordinate_equivalence_pairs": 0}
TIMES = {"ridge": 0.0, "lda": 0.0, "ce": 0.0, "metrics": 0.0,
         "verification_io": 0.0, "serialization": 0.0, "selection": 0.0,
         "mse_objective_audits": 0.0}


def budget():
    deadline(START, plan["fit_wall_cap_seconds"])


def load(desc):
    before = time.perf_counter()
    value = read_array(desc)
    TIMES["verification_io"] += time.perf_counter() - before
    return value


def publish(path, value, binary=False):
    before = time.perf_counter()
    pin = write_new(path, value) if binary else write_json(path, value)
    TIMES["serialization"] += time.perf_counter() - before
    return pin


def candidate_record(method, index, parameter, W, b, diagnostic, X, y, validation_X, validation_y,
                     eligible=True):
    assert W.shape == (X.shape[1], K) and b.shape == (K,)
    assert np.isfinite(W).all() and np.isfinite(b).all()
    before = time.perf_counter()
    training = metrics(X @ W + b, y)
    validation = metrics(validation_X @ W + b, validation_y)
    TIMES["metrics"] += time.perf_counter() - before
    COUNTS["train_metric_affine_applications"] += 1
    COUNTS["validation_affine_applications"] += 1
    return {"id": f"{method}_{index}", "method": method, "menu_index": index,
            "parameter": float(parameter), "eligible": bool(eligible),
            "weight_frobenius_norm": float(np.linalg.norm(W)), "bias_l2_norm": float(np.linalg.norm(b)),
            "training": training, "validation": validation, "diagnostic": diagnostic}, W, b


def run():
    gradient_check = synthetic_gradient_check()
    assert not common.ARRAY_READS, "synthetic check must precede research array reads"
    prep_raw = (ROOT / "PREPARATION.json").read_bytes()
    prep = json.loads(prep_raw)
    assert prep["passed"] and prep["plan_sha256"] == PLAN_SHA
    inputs = checked_json(prep["fit_inputs"])
    assert inputs["plan_sha256"] == PLAN_SHA and len(inputs["rows"]) == 69
    # This process never opens test_inputs.json or any test feature/label array.
    validation_y = load(inputs["validation_labels"])
    validation_ids = load(inputs["validation_ids"])
    assert validation_y.shape == (275,) and np.all((validation_y >= 0) & (validation_y < K))
    output_rows = []
    selected = []
    weights_dir = ROOT / "candidate_arrays"
    weights_dir.mkdir(mode=0o700)
    fit_label_hashes = set()
    fit_id_hashes = set()
    max_original_weight_error = max_original_bias_error = max_original_validation_error = 0.0
    for ri, row in enumerate(inputs["rows"]):
        budget()
        X, y, fit_ids = load(row["fit_features"]), load(row["fit_labels"]), load(row["fit_ids"])
        V = load(row["validation_features"])
        n, d = X.shape
        assert (n, d) == (1845, row["dimension"]) and V.shape == (275, d)
        assert X.dtype == V.dtype == np.float64 and y.shape == (1845,)
        assert np.all((y >= 0) & (y < K)) and np.all(np.bincount(y, minlength=K) > 0)
        assert len(set(fit_ids.tolist())) == n and len(set(validation_ids.tolist())) == 275
        assert not set(fit_ids.tolist()).intersection(validation_ids.tolist())
        fit_label_hashes.add(row["fit_labels"]["payload"]["sha256"])
        fit_id_hashes.add(row["fit_ids"]["payload"]["sha256"])
        mean = X.mean(0)
        centered = X - mean
        Y = np.eye(K)[y]
        target_mean = Y.mean(0)
        centered_targets = Y - target_mean
        lambda0 = 0.001 * d / 108
        assert abs(lambda0 - row["original_lambda"]) <= 1e-18
        candidates = []
        arrays = {}

        before = time.perf_counter()
        u, singular, vt = np.linalg.svd(centered, full_matrices=False)
        COUNTS["svd"] += 1
        rhs = centered.T @ centered_targets
        ut_y = u.T @ centered_targets
        TIMES["ridge"] += time.perf_counter() - before
        for ci, multiplier in enumerate(plan["lambda_multipliers"]):
            budget()
            before = time.perf_counter()
            regularization = lambda0 * multiplier
            W = vt.T @ ((singular / (singular * singular + n * regularization))[:, None] * ut_y)
            b = target_mean - mean @ W
            residual = X @ W + b - Y
            normal = centered.T @ (centered @ W - centered_targets) + n * regularization * W
            normal_scale = max(1.0, float(np.abs(rhs).max()), float(np.abs(n * regularization * W).max()))
            normal_error = float(np.abs(normal).max() / normal_scale)
            bias_error = float(np.abs(residual.mean(0)).max())
            assert normal_error <= 1e-10 and bias_error <= 1e-10, (row["key"], normal_error, bias_error)
            gW = centered.T @ residual / n + regularization * W
            gb = residual.mean(0)
            diagnostic = {"normalized_normal_residual": normal_error, "bias_residual_inf": bias_error,
                "objective": float(np.sum(residual * residual) / (2 * n) + 0.5 * regularization * np.sum(W * W)),
                "residual_optimum_gap_diagnostic": float(np.sum(gW * gW) / (2 * regularization) + 0.5 * np.sum(gb * gb)),
                "singular_min": float(singular.min()), "singular_max": float(singular.max()),
                "regularized_condition": float((singular.max() ** 2 + n * regularization) / (singular.min() ** 2 + n * regularization))}
            TIMES["ridge"] += time.perf_counter() - before
            COUNTS["ridge_candidates"] += 1
            record, W, b = candidate_record("ridge", ci, regularization, W, b, diagnostic, X, y, V, validation_y)
            candidates.append(record)
            arrays[record["id"] + "_W"], arrays[record["id"] + "_b"] = W, b

        original_W = load(row["original_head"]["coefficient"])
        original_b = load(row["original_head"]["head_bias"])
        original_validation = load(row["original_validation_scores"])
        original_checks = {"weight_normalized_error": normalized_error(arrays["ridge_1_W"], original_W),
            "bias_normalized_error": normalized_error(arrays["ridge_1_b"], original_b),
            "validation_score_normalized_error": normalized_error(V @ arrays["ridge_1_W"] + arrays["ridge_1_b"], original_validation)}
        COUNTS["original_validation_affine_applications"] += 1
        assert max(original_checks.values()) <= 1e-8, (row["key"], original_checks)
        max_original_weight_error = max(max_original_weight_error, original_checks["weight_normalized_error"])
        max_original_bias_error = max(max_original_bias_error, original_checks["bias_normalized_error"])
        max_original_validation_error = max(max_original_validation_error, original_checks["validation_score_normalized_error"])

        before = time.perf_counter()
        counts = np.bincount(y, minlength=K)
        priors = counts / n
        means = np.stack([X[y == k].mean(0) for k in range(K)])
        within = X - means[y]
        covariance = within.T @ within / n
        eigenvalues, eigenvectors = np.linalg.eigh(covariance)
        COUNTS["eigh"] += 1
        isotropic_variance = float(np.trace(covariance) / d)
        assert isotropic_variance > 0, "zero within-class variance: no unregistered jitter"
        TIMES["lda"] += time.perf_counter() - before
        for ci, alpha in enumerate(plan["lda_alphas"]):
            budget()
            before = time.perf_counter()
            shrunk = (1 - alpha) * eigenvalues + alpha * isotropic_variance
            assert np.all(shrunk > 0)
            W = eigenvectors @ ((eigenvectors.T @ means.T) / shrunk[:, None])
            b = np.log(priors) - 0.5 * np.sum(means.T * W, axis=0)
            system = (1 - alpha) * covariance + alpha * isotropic_variance * np.eye(d)
            diagnostic = {"within_covariance_denominator": n, "isotropic_variance": isotropic_variance,
                "unshrunk_eigen_min": float(eigenvalues.min()), "unshrunk_eigen_max": float(eigenvalues.max()),
                "shrunk_eigen_min": float(shrunk.min()), "shrunk_condition": float(shrunk.max() / shrunk.min()),
                "linear_system_normalized_residual": normalized_error(system @ W, means.T)}
            assert diagnostic["linear_system_normalized_residual"] <= 1e-8
            TIMES["lda"] += time.perf_counter() - before
            COUNTS["lda_candidates"] += 1
            record, W, b = candidate_record("lda", ci, alpha, W, b, diagnostic, X, y, V, validation_y)
            candidates.append(record)
            arrays[record["id"] + "_W"], arrays[record["id"] + "_b"] = W, b

        for ci, multiplier in enumerate(plan["lambda_multipliers"]):
            budget()
            before = time.perf_counter()
            regularization = lambda0 * multiplier
            scale = np.sqrt(np.mean(centered * centered, axis=0) + regularization)
            Z = centered / scale
            q0 = np.zeros((d + 1) * K)
            q0[d * K:] = np.log(priors) - np.log(priors).mean()
            initial_check = coordinate_equivalence(X, y, mean, scale, regularization, q0)

            def objective(q):
                budget()
                loss, gradient, _ = coordinate_ce(Z, y, scale, regularization, q)
                return loss, gradient

            optimum = minimize(objective, q0, method="L-BFGS-B", jac=True,
                               options=plan["ce_optimizer_options"])
            terminal_check = coordinate_equivalence(X, y, mean, scale, regularization, optimum.x)
            COUNTS["raw_coordinate_equivalence_pairs"] += 2
            COUNTS["optimizer_iterations"] += int(optimum.nit)
            COUNTS["optimizer_function_gradient_evaluations"] += int(optimum.nfev)
            W = optimum.x[:d * K].reshape(d, K) / scale[:, None]
            b = optimum.x[d * K:] - mean @ W
            diagnostic = {"objective": float(optimum.fun), "iterations": int(optimum.nit),
                "function_gradient_evaluations": int(optimum.nfev), "njev": int(optimum.njev),
                "solver_status": int(optimum.status), "solver_success": bool(optimum.success),
                "solver_message": str(optimum.message), "budget_limited": bool(optimum.status == 1),
                "initial_equivalence": initial_check, "terminal_equivalence": terminal_check,
                "scale_min": float(scale.min()), "scale_max": float(scale.max()),
                "objective_preserving_coordinate_transform": True}
            TIMES["ce"] += time.perf_counter() - before
            COUNTS["ce_candidates"] += 1
            record, W, b = candidate_record("ce", ci, regularization, W, b, diagnostic, X, y, V, validation_y,
                                            eligible=(optimum.success or optimum.status == 1))
            candidates.append(record)
            arrays[record["id"] + "_W"], arrays[record["id"] + "_b"] = W, b

        before = time.perf_counter()
        reference_W, reference_b = arrays["ridge_1_W"], arrays["ridge_1_b"]
        reference_residual = X @ reference_W + reference_b - Y
        reference_objective = float(np.sum(reference_residual ** 2) / (2 * n) + 0.5 * lambda0 * np.sum(reference_W ** 2))
        reference_grad_W = X.T @ reference_residual / n + lambda0 * reference_W
        reference_grad_b = reference_residual.mean(0)
        for candidate in candidates:
            W, b = arrays[candidate["id"] + "_W"], arrays[candidate["id"] + "_b"]
            residual = X @ W + b - Y
            objective_value = float(np.sum(residual ** 2) / (2 * n) + 0.5 * lambda0 * np.sum(W ** 2))
            delta_W, delta_b = W - reference_W, b - reference_b
            delta_scores = X @ delta_W + delta_b
            quadratic = float(np.sum(delta_scores ** 2) / (2 * n) + 0.5 * lambda0 * np.sum(delta_W ** 2))
            cross = float(np.sum(reference_grad_W * delta_W) + np.sum(reference_grad_b * delta_b))
            candidate["mse_middle_lambda_comparison"] = {"lambda": lambda0, "objective": objective_value,
                "reference_ridge_objective": reference_objective, "objective_excess": objective_value - reference_objective,
                "quadratic_term": quadratic, "residual_cross_term": cross,
                "quadratic_identity_normalized_error": normalized_error(objective_value - reference_objective, quadratic + cross)}
            assert candidate["mse_middle_lambda_comparison"]["quadratic_identity_normalized_error"] <= 1e-8
        TIMES["mse_objective_audits"] += time.perf_counter() - before

        before = time.perf_counter()
        winners = {}
        for method in ("ridge", "lda", "ce"):
            eligible = [c for c in candidates if c["method"] == method and c["eligible"]]
            assert eligible, ("no eligible candidate; no test", row["key"], method)
            winner = min(eligible, key=lambda c: (-c["validation"]["correct"], -c["validation"]["macro_f1"],
                                                  c["weight_frobenius_norm"], c["menu_index"]))
            winners[method] = winner["id"]
        TIMES["selection"] += time.perf_counter() - before
        before = time.perf_counter()
        buffer = io.BytesIO()
        np.savez(buffer, **arrays)
        array_pin = write_new(weights_dir / (row["key"].replace("/", "__") + ".npz"), buffer.getvalue())
        TIMES["serialization"] += time.perf_counter() - before
        record = {k: row[k] for k in ("key", "seed", "arm", "mode", "dimension")}
        record.update({"candidates": candidates, "selected": winners, "candidate_arrays": array_pin,
                       "original_ridge_parity": original_checks})
        output_rows.append(record)
        for method, winner in winners.items():
            selected.append({"key": row["key"], "method": method, "candidate_id": winner,
                             "candidate_arrays": array_pin})
        publish(ROOT / (f"progress_{ri + 1:02d}.json"), record)
        print(json.dumps({"phase": "fit", "completed_representations": ri + 1, "of": 69,
                          "completed_candidates": 9 * (ri + 1), "wall_seconds": time.perf_counter() - START}), flush=True)

    assert len(output_rows) == 69 and len(selected) == 207
    assert len(fit_label_hashes) == len(fit_id_hashes) == 1
    assert COUNTS["ridge_candidates"] == COUNTS["lda_candidates"] == COUNTS["ce_candidates"] == 207
    assert COUNTS["svd"] == COUNTS["eigh"] == 69
    assert not any("/test/" in str(v["key"]) or str(v["key"]).startswith("test/") for v in common.ARRAY_READS.values())
    budget()
    report = {"schema": "frozen_readout_fit_result_v1", "status": "COMPLETE", "passed": True,
        "plan_sha256": PLAN_SHA, "preparation_sha256": sha(prep_raw), "fit_inputs": prep["fit_inputs"],
        "historically_exposed_test": True, "fresh_blind_claimed": False, "rows": output_rows,
        "aliases": inputs["aliases"], "counts": COUNTS, "time_categories_seconds": TIMES.copy(),
        "wall_seconds_before_final_report_and_seal": time.perf_counter() - START,
        "cpu_seconds_before_final_report_and_seal": time.process_time() - CPU_START,
        "synthetic_gradient_check": gradient_check, "array_reads": common.ARRAY_READS,
        "maximum_original_ridge_errors": {"weight": max_original_weight_error, "bias": max_original_bias_error,
                                           "validation_score": max_original_validation_error},
        "runtime": {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
                    "platform": platform.platform(), "blas_threads_requested": 1},
        "test_arrays_read": 0}
    report_pin = publish(ROOT / "FIT_RESULT.json", report)
    seal = {"schema": "frozen_readout_all_selections_seal_v1", "plan_sha256": PLAN_SHA,
        "fit_report": report_pin, "fit_inputs": prep["fit_inputs"], "test_inputs": prep["test_inputs"],
        "selected": selected, "aliases": inputs["aliases"], "canonical_selected_heads": 207,
        "logical_selected_heads": 216, "test_arrays_read_before_seal": 0}
    seal_pin = publish(ROOT / "SELECTION_SEAL.json", seal)
    receipt = {"schema": "frozen_readout_fit_execution_receipt_v1", "status": "succeeded", "passed": True,
        "plan_sha256": PLAN_SHA, "fit_report": report_pin, "selection_seal": seal_pin,
        "wall_seconds_through_report_and_seal": time.perf_counter() - START,
        "cpu_seconds_through_report_and_seal": time.process_time() - CPU_START,
        "time_categories_seconds_through_seal": TIMES, "counts": COUNTS, "test_arrays_read": 0}
    receipt_pin = publish(ROOT / "FIT_EXECUTION_RECEIPT.json", receipt)
    print(json.dumps({"phase": "fit_terminal", "status": "succeeded", "receipt": receipt_pin,
                      "selection_seal": seal_pin, "wall_seconds": time.perf_counter() - START}), flush=True)


try:
    run()
except BaseException as error:
    failure = {"schema": "frozen_readout_fit_failure_v1", "status": "failed", "plan_sha256": PLAN_SHA,
               "error_type": type(error).__name__, "error": str(error), "counts": COUNTS,
               "wall_seconds": time.perf_counter() - START, "test_arrays_read": 0,
               "no_test_authorized_by_this_fit": True}
    write_json(ROOT / "FIT_FAILURE.json", failure)
    print(json.dumps(failure), flush=True)
    raise
