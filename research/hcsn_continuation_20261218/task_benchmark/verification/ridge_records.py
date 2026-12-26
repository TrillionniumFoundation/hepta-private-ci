"""Saved normal-equation residuals and readout-selection audit; no solves."""

import numpy as np

from audit_common import finite_nonnegative, metric_record, file_hash
from record_checks import (check_costs, check_metric, check_test,
                           examples_for_calls, near)


def verify_ridge(audit, record, folder, protocol, data):
    name = "ridge"
    candidates = record["candidates"]
    grid = protocol["ridge"]["lambdas"]
    audit.equal("ridge:lambda_prefix", [row["lambda"] for row in candidates], grid[:len(candidates)])
    audit.check("ridge:bounded_search", len(candidates) <= len(grid), "receipt-consistency")
    complete = len(candidates) == len(grid)
    audit.equal("ridge:full_grid_flag", record["full_grid_completed"], complete)
    audit.equal("ridge:fitted_coefficients", record["fitted_readout_coefficients"], 89 * 6, "static-arithmetic")
    audit.equal("ridge:frozen_encoder_parameters", record["frozen_encoder_parameters"], 1152 * 88 + 88 + 176, "static-arithmetic")
    audit.equal("ridge:backward_calls", record["backward_calls"], 0)
    selected = None
    if candidates:
        selected = min(range(len(candidates)), key=lambda i: (-candidates[i]["validation"]["macro_f1"],
                                                             candidates[i]["validation"]["cross_entropy"], i))
        audit.equal("ridge:selected_lambda", record["selected_lambda"], candidates[selected]["lambda"])
    else:
        audit.equal("ridge:no_selected_lambda", record["selected_lambda"], None)
    path = folder / "fit_arrays.npz"
    if candidates or path.is_file():
        if not audit.check("ridge:fit_raw_present", path.is_file(), "artifact-coverage"):
            return
        with np.load(path, allow_pickle=False) as archive:
            raw = {key: archive[key] for key in archive.files}
        audit.report["ridge_raw_sha256"] = file_hash(path)
        gram, rhs = raw["training_gram"], raw["training_rhs"]
        audit.check("ridge:normal_equation_shapes", gram.shape == (89, 89) and rhs.shape == (89, 6))
        audit.check("ridge:finite_normal_equations", np.isfinite(gram).all() and np.isfinite(rhs).all())
        near(audit, "ridge:gram_symmetry", gram, gram.T, 1e-10, 1e-10)
        near(audit, "ridge:intercept_gram", gram[-1, -1], 1.0)
        near(audit, "ridge:intercept_target_mean", rhs[-1], np.bincount(data["train_y"], minlength=6) / len(data["train_y"]))
        audit.check("ridge:training_labels", np.array_equal(raw["training_labels"], data["train_y"]), "identity")
        audit.check("ridge:validation_labels", np.array_equal(raw["validation_labels"], data["validation_y"]), "identity")
        mean, std, scale = raw["mean"], raw["raw_std"], raw["scale"]
        audit.check("ridge:feature_stat_shapes", mean.shape == std.shape == scale.shape == (88,))
        audit.check("ridge:finite_feature_stats", np.isfinite(mean).all() and np.isfinite(std).all()
                    and np.isfinite(scale).all() and np.all(std >= 0) and np.all(scale > 0))
        audit.check("ridge:standardization_floor", np.array_equal(scale, np.maximum(std, protocol["ridge"]["feature_standardization"]["std_floor"])))
        near(audit, "ridge:standardized_feature_variance", np.diag(gram)[:-1], (std / scale) ** 2, 1e-9, 1e-9)
        near(audit, "ridge:centered_feature_means", gram[:-1, -1], np.zeros(88), 1e-7, 0)
        penalty = np.eye(89)
        penalty[-1, -1] = 0
        residuals = []
        for index, candidate in enumerate(candidates):
            label = f"ridge:lambda_{index}"
            weights = raw[f"coefficients_{index}"]
            scores = raw[f"validation_scores_{index}"]
            audit.check(label + ":coefficient_shape_finite", weights.shape == (89, 6) and np.isfinite(weights).all())
            matrix = gram + candidate["lambda"] * penalty
            residual = matrix @ weights - rhs
            denominator = np.linalg.norm(matrix, ord=np.inf) * np.linalg.norm(weights, ord=np.inf) + np.linalg.norm(rhs, ord=np.inf)
            relative_residual = float(np.linalg.norm(residual, ord=np.inf) / max(denominator, np.finfo(float).tiny))
            audit.check(label + ":normal_equation_residual", np.isfinite(relative_residual) and relative_residual <= 1e-11,
                        details={"relative_backward_residual": relative_residual if np.isfinite(relative_residual) else None,
                                 "threshold": 1e-11})
            residuals.append(relative_residual if np.isfinite(relative_residual) else None)
            check_metric(audit, label + ":validation", candidate["validation"], metric_record(scores, raw["validation_labels"]))
            audit.check(label + ":solve_seconds", finite_nonnegative(candidate["solve_seconds"]), "receipt-consistency")
        audit.report["ridge_relative_residuals"] = residuals
        if selected is not None and record["test"] is not None and (folder / "test_predictions.npz").is_file():
            with np.load(folder / "test_predictions.npz", allow_pickle=False) as archive:
                test_weights = archive["selected_coefficients"]
            audit.check("ridge:selected_coefficients_used", np.array_equal(test_weights, raw[f"coefficients_{selected}"]))
    counts = record["ledger"]["counts"]
    known_counts = {"training_feature_forward_calls", "training_feature_examples",
                    "validation_feature_forward_calls", "validation_feature_examples",
                    "linear_solves", "validation_passes", "validation_readout_examples",
                    "test_feature_forward_calls", "test_feature_examples", "test_passes",
                    "test_readout_examples"}
    audit.check("ridge:all_count_fields_recognized", set(counts) <= known_counts, "receipt-consistency")
    batch = protocol["training"]["batch_size"]
    nt, nv, ns = len(data["train_y"]), len(data["validation_y"]), len(data["test_y"])
    bt, bv, bs = [(n + batch - 1) // batch for n in (nt, nv, ns)]
    for prefix, total, maximum in (("training_feature", nt, bt),
                                    ("validation_feature", nv, bv), ("test_feature", ns, bs)):
        calls = counts.get(prefix + "_forward_calls", 0)
        audit.check("ridge:" + prefix + ":call_budget", 0 <= calls <= maximum, "receipt-consistency")
        audit.equal("ridge:" + prefix + ":examples", counts.get(prefix + "_examples", 0), examples_for_calls(calls, total, batch))
    if candidates:
        audit.equal("ridge:complete_training_features", counts.get("training_feature_forward_calls", 0), bt)
        audit.equal("ridge:complete_validation_features", counts.get("validation_feature_forward_calls", 0), bv)
    solves = counts.get("linear_solves", 0)
    audit.check("ridge:solve_count_prefix", len(candidates) <= solves <= min(len(candidates) + 1, len(grid)), "receipt-consistency")
    audit.equal("ridge:validation_pass_count", counts.get("validation_passes", 0), len(candidates))
    audit.equal("ridge:validation_readout_examples", counts.get("validation_readout_examples", 0), len(candidates) * nv)
    audit.equal("ridge:ledger_backward_calls", counts.get("backward_calls", 0), 0)
    audit.equal("ridge:no_optimizer_updates", counts.get("optimizer_updates", 0), 0)
    solve_seconds = sum(candidate["solve_seconds"] for candidate in candidates)
    audit.check("ridge:solve_costs_covered", record["ledger"]["seconds"].get("solves", 0.0) + 1e-8 >= solve_seconds, "receipt-consistency")
    if complete:
        near(audit, "ridge:all_solve_costs", record["ledger"]["seconds"]["solves"], solve_seconds, 1e-8, 1e-10)
    check_test(audit, name, record, folder, data, complete)
    audit.check("ridge:test_calls_require_start", counts.get("test_feature_forward_calls", 0) == 0
                or record["test_evaluations_started"] == 1, "receipt-consistency")
    audit.equal("ridge:test_readout_examples", counts.get("test_readout_examples", 0), ns if record["test"] is not None else 0)
    if record["test"] is not None:
        audit.equal("ridge:complete_test_features", counts.get("test_feature_forward_calls", 0), bs)
    if record["status"] == "complete":
        audit.check("ridge:complete_means_grid_and_test", complete and record["test"] is not None, "receipt-consistency")
        audit.equal("ridge:complete_solve_count", solves, len(grid))
    elif record["status"] in ("failed", "budget-exhausted"):
        audit.check("ridge:failure_recorded", bool(record.get("error", {}).get("type")), "receipt-consistency")
    else:
        audit.check("ridge:recognized_terminal_status", False, "receipt-consistency")
    check_costs(audit, name, record)
