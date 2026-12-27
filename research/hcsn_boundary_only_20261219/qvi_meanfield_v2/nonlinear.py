"""Residual-controlled damped Newton; no radius proportional to the initial state."""

from types import SimpleNamespace

import numpy as np


TARGET_RESIDUAL = 2e-13
MAX_ITERATIONS = 24
MAX_BACKTRACKS = 30
ARMIJO = 1e-4


def norm(values):
    maximum = float(np.max(np.abs(values)))
    return 0. if maximum == 0 else maximum * float(np.sqrt(np.sum((values / maximum) ** 2)))


def damped_newton(evaluate, initial, feasible, domain_errors=()):
    """Return all attempted steps; callers independently enforce their admission gate."""
    current = np.asarray(initial, dtype=float).copy()
    records, nfev, reason, success = [], 0, "iteration_limit", False
    if not feasible(current):
        raise ValueError("Newton initialization is outside the admitted candidate box")
    data = evaluate(current)
    nfev += 1
    for iteration in range(MAX_ITERATIONS + 1):
        residual = np.asarray(data[0], dtype=float).copy()
        jacobian = np.asarray(data[1], dtype=float).copy()
        if not np.isfinite(residual).all() or not np.isfinite(jacobian).all():
            reason = "nonfinite_residual_or_jacobian"
            break
        maximum = float(np.max(np.abs(residual)))
        if maximum <= TARGET_RESIDUAL:
            reason, success = "absolute_residual", True
            break
        if iteration == MAX_ITERATIONS:
            break
        try:
            direction = np.linalg.solve(jacobian, -residual)
        except np.linalg.LinAlgError as error:
            reason = "linear_solve_failed: " + str(error)
            break
        if not np.isfinite(direction).all():
            reason = "nonfinite_newton_direction"
            break
        magnitude = norm(residual)
        condition = float(np.linalg.cond(jacobian))
        record = {"iteration": iteration, "x": current.copy(), "residual": residual,
                  "jacobian": jacobian, "direction": direction,
                  "jacobian_condition": condition if np.isfinite(condition) else None,
                  "attempts": []}
        accepted = False
        for backtrack in range(MAX_BACKTRACKS + 1):
            alpha = 2. ** (-backtrack)
            trial = current + alpha * direction
            attempt = {"alpha": alpha, "x": trial.copy(), "domain_admitted": bool(feasible(trial))}
            record["attempts"].append(attempt)
            if not attempt["domain_admitted"]:
                attempt["accepted"] = False
                continue
            try:
                trial_data = evaluate(trial)
                nfev += 1
            except domain_errors as error:
                nfev += 1
                attempt.update({"accepted": False, "evaluation_error": type(error).__name__ + ": " + str(error)})
                continue
            trial_residual = np.asarray(trial_data[0], dtype=float)
            if not np.isfinite(trial_residual).all():
                attempt.update({"accepted": False, "evaluation_error": "nonfinite trial residual"})
                continue
            trial_norm = norm(trial_residual)
            limit = np.sqrt(1 - 2 * ARMIJO * alpha) * magnitude
            accepted = bool(trial_norm <= limit)
            attempt.update({"residual": trial_residual.copy(), "norm": trial_norm,
                            "armijo_norm_limit": limit, "accepted": accepted})
            if accepted:
                current, data = trial, trial_data
                record["accepted_alpha"] = alpha
                break
        records.append(record)
        if not accepted:
            reason = "line_search_failed"
            break
    return SimpleNamespace(x=current, success=success, nfev=nfev, message=reason,
                           target_residual=TARGET_RESIDUAL, records=records)
