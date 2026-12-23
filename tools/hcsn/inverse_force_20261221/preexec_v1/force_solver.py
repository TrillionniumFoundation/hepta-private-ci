"""Small fixed-head target solves and two-bound constrained drive regression."""

import numpy as np


def effective_coefficients(parameters):
    parameters = np.asarray(parameters, dtype=np.float64)
    if parameters.shape != (166,) or not np.isfinite(parameters).all():
        raise ValueError("expected 166 finite raw parameters")
    result = np.empty((4, 8), dtype=np.float64)
    for upper in range(4):
        cell = upper + 4
        result[upper, :2] = parameters[[20 + cell, 44 + cell]]
        result[upper, 2:6] = parameters[52 + 4 * upper:56 + 4 * upper]
        result[upper, 6:] = np.logaddexp(0.0, parameters[28 + 2 * cell:30 + 2 * cell])
    return result


def feature_targets(table, head, specification):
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
    other = logits.copy()
    other[np.arange(256), labels] = -np.inf
    gap = np.maximum(0.0, specification["margin"] + other.max(axis=1)
                     - logits[np.arange(256), labels])
    residual = np.zeros_like(logits)
    residual[np.arange(256), labels] = gap
    residual -= residual.mean(axis=1, keepdims=True)
    matrix = head @ head.T + specification["lambda_f"] * np.eye(8)
    rhs = residual @ head.T
    delta = np.linalg.solve(matrix, rhs.T).T
    relative_residual = float(np.max(np.abs(delta @ matrix.T - rhs))
                              / (1.0 + np.max(np.abs(rhs))))
    if not np.isfinite(delta).all() or relative_residual > specification["head_solve_relative_residual_limit"]:
        raise ValueError("fixed-head ridge solve failed residual gate")
    infinity_norm = np.max(np.abs(delta), axis=1)
    cap = specification["per_example_infinity_cap"]
    factors = np.ones(256)
    oversized = infinity_norm > cap
    factors[oversized] = cap / infinity_norm[oversized]
    delta *= factors[:, None]
    return indices, delta, {
        "margin_violations": int(np.count_nonzero(gap)),
        "directionally_capped_examples": int(np.count_nonzero(oversized)),
        "maximum_uncapped_displacement": float(infinity_norm.max()),
        "maximum_capped_displacement": float(np.max(np.abs(delta))),
        "head_solve_relative_residual": relative_residual,
        "head_system_condition_number": float(np.linalg.cond(matrix)),
        "maximum_residual_class_mean": float(np.max(np.abs(residual.mean(axis=1)))),
    }


def solve_cell(gram, rhs, y_square, rows, anchor, specification):
    gram = np.asarray(gram, dtype=np.float64)
    rhs = np.asarray(rhs, dtype=np.float64)
    anchor = np.asarray(anchor, dtype=np.float64)
    if rows != 256 * 80 or gram.shape != (8, 8) or rhs.shape != (8,):
        raise ValueError("collocation shape differs from frozen protocol")
    if not np.isfinite(gram).all() or not np.isfinite(rhs).all() or not np.isfinite(y_square):
        raise ValueError("nonfinite collocation statistics")
    mean_gram = gram / rows
    if np.any(np.diag(mean_gram) < 0.0):
        raise ValueError("negative squared-feature statistic")
    scales = np.maximum(np.sqrt(np.diag(mean_gram)), 1e-8)
    scales[0] = 1.0
    normalized_gram = mean_gram / np.outer(scales, scales)
    normalized_rhs = rhs / rows / scales
    beta_anchor = scales * anchor
    regularization = specification["lambda_drive"]
    matrix = normalized_gram + regularization * np.eye(8)
    target = normalized_rhs + regularization * beta_anchor
    eigenvalues = np.linalg.eigvalsh(matrix)
    if not np.all(eigenvalues > 0.0):
        raise ValueError("regularized drive system is not positive definite")
    gain_min = specification["effective_gain_lower_bound"]
    lower = scales * gain_min
    tolerance = specification["kkt_relative_tolerance"] * (1.0 + np.max(np.abs(target)))
    candidates = []
    eligible = []
    for mask in range(4):
        active = [6 + bit for bit in range(2) if mask & (1 << bit)]
        free = [index for index in range(8) if index not in active]
        beta = np.zeros(8)
        beta[active] = lower[active]
        beta[free] = np.linalg.solve(
            matrix[np.ix_(free, free)],
            target[free] - matrix[np.ix_(free, active)] @ beta[active],
        )
        coefficients = beta / scales
        # This emits the prescribed active equality, not a post-solve clamp.
        coefficients[active] = gain_min
        beta = scales * coefficients
        gradient = matrix @ beta - target
        primal_ok = bool(np.isfinite(beta).all() and np.all(coefficients[6:] >= gain_min))
        free_residual = float(np.max(np.abs(gradient[free])))
        active_minimum = float(np.min(gradient[active])) if active else None
        dual_ok = active_minimum is None or active_minimum >= -tolerance
        valid = bool(primal_ok and free_residual <= tolerance and dual_ok)
        objective = float(0.5 * beta @ matrix @ beta - target @ beta)
        mse = float(beta @ normalized_gram @ beta - 2 * normalized_rhs @ beta + y_square / rows)
        penalty = float(regularization * np.sum((beta - beta_anchor) ** 2))
        record = {
            "active_gain_mask": mask, "primal_valid": primal_ok,
            "free_stationarity_max": free_residual,
            "active_gradient_min": active_minimum, "kkt_tolerance": float(tolerance),
            "kkt_valid": valid, "quadratic_objective_without_constant": objective,
            "mean_squared_drive_residual": mse, "ridge_penalty": penalty,
            "total_registered_objective": mse + penalty,
            "effective_coefficients": coefficients.tolist(),
        }
        candidates.append(record)
        if valid:
            eligible.append(record)
    chosen = min(eligible, key=lambda item: item["quadratic_objective_without_constant"]) if eligible else None
    return {
        "success": chosen is not None, "rows": rows, "column_scales": scales.tolist(),
        "system_minimum_eigenvalue": float(eigenvalues.min()),
        "system_condition_number": float(eigenvalues.max() / eigenvalues.min()),
        "raw_anchor_effective_coefficients": anchor.tolist(),
        "active_set_candidates": candidates, "chosen": chosen,
    }


def fit_coefficients(statistics, raw_anchor, specification):
    if not statistics["feasible"]:
        raise ValueError("infeasible trajectory must not enter drive regression")
    cells = [solve_cell(statistics["gram"][upper], statistics["rhs"][upper],
                        statistics["y_square"][upper], statistics["rows"][upper],
                        raw_anchor[upper], specification) for upper in range(4)]
    success = all(cell["success"] for cell in cells)
    coefficients = [cell["chosen"]["effective_coefficients"] for cell in cells] if success else None
    return {"success": success, "cells": cells, "coefficients": coefficients}
