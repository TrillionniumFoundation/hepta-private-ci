"""Preserve the uncapped CE direction and diagnose the actual reachability target."""

import numpy as np


def ce_rows(logits, labels):
    maximum = logits.max(axis=1)
    return maximum + np.log(np.exp(logits - maximum[:, None]).sum(axis=1)) - logits[np.arange(len(labels)), labels]


def prepare_targets(table, head, specification):
    """The v2 head solve/cap, retaining its original direction for the v3 bound."""
    table = np.asarray(table, dtype=np.float64)
    if table.shape != (256, 20) or not np.isfinite(table).all():
        raise ValueError("unexpected fit feature table")
    indices = (37 * np.arange(256) + 17) % 1000
    if not np.array_equal(table[:, 0], indices):
        raise ValueError("fit feature order differs from protocol")
    labels = table[:, 1].astype(np.int64)
    if not np.array_equal(labels, table[:, 1]) or np.any((labels < 0) | (labels > 9)):
        raise ValueError("invalid feature-table labels")
    logits = table[:, 10:20]
    probabilities = np.exp(logits - logits.max(axis=1, keepdims=True))
    probabilities /= probabilities.sum(axis=1, keepdims=True)
    output_error = -probabilities
    output_error[np.arange(256), labels] += 1.0
    residual = output_error - output_error.mean(axis=1, keepdims=True)
    matrix_a = head @ head.T
    matrix = matrix_a + specification["lambda_f"] * np.eye(8)
    rhs = residual @ head.T
    uncapped = np.linalg.solve(matrix, rhs.T).T
    relative_residual = float(np.max(np.abs(uncapped @ matrix.T - rhs))
                              / (1.0 + np.max(np.abs(rhs))))
    if not np.isfinite(uncapped).all() or relative_residual > specification["head_solve_relative_residual_limit"]:
        raise ValueError("fixed-head ridge solve failed residual gate")
    infinity_norm = np.max(np.abs(uncapped), axis=1)
    factors = np.ones(256)
    oversized = infinity_norm > specification["per_example_infinity_cap"]
    factors[oversized] = specification["per_example_infinity_cap"] / infinity_norm[oversized]
    delta = uncapped * factors[:, None]
    logit_direction = uncapped @ head
    solve_error = uncapped @ matrix.T - output_error @ head.T
    state = {
        "logits": logits, "labels": labels, "head": head, "uncapped": uncapped,
        "cap": factors, "delta": delta, "quadratic_a": np.sum(logit_direction ** 2, axis=1),
        "norm_squared": np.sum(uncapped ** 2, axis=1),
        "error_dot_direction": np.sum(solve_error * uncapped, axis=1),
        "baseline_ce": ce_rows(logits, labels),
    }
    record = {
        "output_error": "analytic e_y-softmax(logits); no body BP/JVP",
        "directionally_capped_examples": int(np.count_nonzero(oversized)),
        "maximum_uncapped_displacement": float(infinity_norm.max()),
        "maximum_capped_displacement": float(np.max(np.abs(delta))),
        "head_solve_relative_residual": relative_residual,
        "head_system_condition_number": float(np.linalg.cond(matrix)),
        "maximum_residual_class_mean": float(np.max(np.abs(residual.mean(axis=1)))),
        "baseline_mean_ce": float(state["baseline_ce"].mean()),
        "per_example_cap": factors.tolist(), "uncapped_directions": uncapped.tolist(),
        "diagnostic_scope": "floating point quantities, not rigorous interval bounds or fitted-body descent guarantees",
    }
    return indices, delta, state, record


def diagnose_reachable(state, statistics, adjusted_table, specification, registered_scales):
    records = statistics["examples"]
    if not statistics["feasible"] or len(records) != 256 or not all(row["complete"] for row in records):
        raise ValueError("incomplete reachability stage cannot enter candidate generation")
    indices = (37 * np.arange(256) + 17) % 1000
    if not np.array_equal([row["sample"] for row in records], indices):
        raise ValueError("reachability examples differ from the registered panel")
    beta = np.asarray([row["beta"] for row in records], dtype=np.float64)
    if not np.isfinite(beta).all() or np.any((beta < 0.0) | (beta > 1.0)):
        raise ValueError("invalid reachability factors")
    expected = state["delta"] * beta[:, None]
    if adjusted_table.shape != (256, 9) or not np.array_equal(adjusted_table[:, 0], indices):
        raise ValueError("adjusted target file differs from the registered panel")
    if not np.array_equal(adjusted_table[:, 1:], expected):
        raise ValueError("adjusted targets differ from whole-vector beta contraction")
    diagnostics = []
    for scale in registered_scales:
        alpha = state["cap"] * beta * scale
        actual_delta = scale * adjusted_table[:, 1:]
        actual_ce = ce_rows(state["logits"] + actual_delta @ state["head"], state["labels"])
        change = actual_ce - state["baseline_ce"]
        exact_bound = -alpha * ((1.0 - alpha / 4.0) * state["quadratic_a"]
                                + specification["lambda_f"] * state["norm_squared"])
        correction = alpha * state["error_dot_direction"]
        corrected_bound = exact_bound + correction
        diagnostics.append({
            "trajectory_scale": scale, "mean_target_ce": float(actual_ce.mean()),
            "maximum_pointwise_ce_change": float(change.max()),
            "maximum_exact_arithmetic_bound": float(exact_bound.max()),
            "maximum_residual_correction": float(correction.max()),
            "maximum_residual_corrected_bound": float(corrected_bound.max()),
            "maximum_observed_excess_over_bound": float(np.max(change - corrected_bound)),
            "ce_increases_above_1e_12": int(np.count_nonzero(change > 1e-12)),
            "bound_excesses_above_1e_12": int(np.count_nonzero(change - corrected_bound > 1e-12)),
            "maximum_direction_roundoff": float(np.max(np.abs(actual_delta - alpha[:, None] * state["uncapped"]))),
            "per_example_alpha": alpha.tolist(), "per_example_ce_change": change.tolist(),
            "per_example_residual_corrected_bound": corrected_bound.tolist(),
        })
    return {
        "beta_minimum": float(beta.min()), "beta_mean": float(beta.mean()),
        "beta_quantiles_0_25_50_75_100": np.quantile(beta, [0, .25, .5, .75, 1]).tolist(),
        "beta_contracted_examples": int(np.count_nonzero(beta < 1)),
        "zero_beta_count": int(np.count_nonzero(beta == 0)), "per_example_beta": beta.tolist(),
        "zero_adjusted_target_count": int(np.count_nonzero(np.max(np.abs(expected), axis=1) == 0)),
        "maximum_adjusted_target_norm_infinity": float(np.max(np.abs(expected))),
        "per_example_adjusted_target_norm_infinity": np.max(np.abs(expected), axis=1).tolist(),
        "minimum_actual_q_margin_by_scale": np.min([row["actual_q_margin"] for row in records], axis=0).tolist(),
        "fixed_head_diagnostics": diagnostics,
        "alpha_zero_interpretation": "alpha=0 gives the non-strict bound 0; no positive progress is claimed",
    }
