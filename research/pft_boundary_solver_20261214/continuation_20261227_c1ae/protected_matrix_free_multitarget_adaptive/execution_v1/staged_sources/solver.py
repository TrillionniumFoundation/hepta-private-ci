"""Bounded matrix-free projected Gauss-Newton with nonlinear correction."""

import time

import numpy as np

from adapter import BudgetExceeded, SnapshotMismatch, require_same_snapshot, vector


class Projection:
    """Three-dimensional protection Gram; no 27-by-27 projection is stored."""

    def __init__(self, linearization, settings):
        self.linearization = linearization
        self.ledger = linearization.ledger
        if linearization.output_size != 3:
            raise ValueError("the declared hard-protection profile has three outputs")
        columns = []
        for column in np.eye(3):
            self.ledger.add("protection_gram_columns")
            columns.append(linearization.jvp(linearization.vjp(column)))
        gram_raw = np.column_stack(columns)
        with self.ledger.operation("protection_gram_analysis"):
            self.asymmetry = float(np.linalg.norm(gram_raw - gram_raw.T))
            self.gram = (gram_raw + gram_raw.T) / 2.0
            self.eigenvalues = np.linalg.eigvalsh(self.gram)
        if (
            not np.isfinite(self.eigenvalues).all()
            or self.eigenvalues[0]
            < settings["minimum_observed_protection_gram_eigenvalue"]
        ):
            raise ValueError("observed protection Gram fails the declared lower bound")

    def normal(self, dual):
        dual = vector(dual, 3, "protection dual")
        with self.ledger.operation("protection_small_linear_solve"):
            solved = np.linalg.solve(self.gram, dual)
        return self.linearization.vjp(solved)

    def project(self, direction):
        self.ledger.add("projections")
        direction = vector(direction, 27, "projection direction")
        return direction - self.normal(self.linearization.jvp(direction))


def projected_cg(target_linearization, projection, gradient, settings):
    require_same_snapshot(target_linearization, projection.linearization)
    ledger = target_linearization.ledger
    damping = settings["search_damping"]
    relative = settings["projected_linear_relative_factor"]
    machine = np.finfo(np.float64).eps

    def metric(direction):
        ledger.add("gauss_newton_operator_applications")
        return (
            target_linearization.vjp(target_linearization.jvp(direction))
            + damping * direction
        )

    def operator(direction):
        return projection.project(metric(projection.project(direction)))

    rhs = -projection.project(gradient)
    step = np.zeros(27, dtype=np.float64)
    residual = rhs.copy()
    direction = residual.copy()
    squared = float(residual @ residual)
    history = []
    for iteration in range(settings["max_cg_iterations"]):
        ledger.add("cg_iterations")
        applied = operator(direction)
        denominator = float(direction @ applied)
        lower = 0.5 * damping * float(direction @ direction)
        if not np.isfinite(denominator) or denominator <= 0.0 or denominator < lower:
            return None, {"reason": "nonpositive_or_inconsistent_curvature", "history": history}
        coefficient = squared / denominator
        step = projection.project(step + coefficient * direction)
        metric_step = metric(step)
        true_residual = projection.project(metric_step + gradient)
        tangent = projection.linearization.jvp(step)
        step_norm = float(np.linalg.norm(step))
        measured = float(np.linalg.norm(true_residual))
        threshold = relative * damping * step_norm
        arithmetic = (
            settings["linear_arithmetic_slack_factor"]
            * machine
            * (float(np.linalg.norm(metric_step)) + float(np.linalg.norm(gradient)) + 1e-30)
        )
        tangent_tolerance = (
            settings["linear_arithmetic_slack_factor"] * machine * (1.0 + step_norm)
        )
        derivative = float(gradient @ step)
        descent_bound = -(1.0 - relative) * damping * step_norm**2
        history.append({
            "iteration": iteration + 1,
            "true_projected_residual_l2": measured,
            "relative_threshold": threshold,
            "linear_arithmetic_slack": arithmetic,
            "tangent_residual_l2": float(np.linalg.norm(tangent)),
            "tangent_tolerance": tangent_tolerance,
            "gradient_dot_step": derivative,
            "descent_bound": descent_bound,
            "curvature": denominator,
        })
        if (
            measured <= threshold + arithmetic
            and np.linalg.norm(tangent) <= tangent_tolerance
            and derivative <= descent_bound + arithmetic * step_norm
            and derivative < 0.0
        ):
            return step, {
                "reason": "true_residual_and_descent_met",
                "iterations": iteration + 1,
                "history": history,
                "true_projected_residual": true_residual.tolist(),
                "tangent_residual": tangent.tolist(),
            }
        # Recompute from the fixed actual operator, rather than trusting only
        # the recurrence residual. All repeated work is charged above.
        residual = rhs - operator(step)
        next_squared = float(residual @ residual)
        if next_squared <= 0.0 or not np.isfinite(next_squared):
            return None, {"reason": "residual_stagnated_before_true_gate", "history": history}
        direction = projection.project(residual + (next_squared / squared) * direction)
        squared = next_squared
    return None, {"reason": "cg_iteration_budget", "history": history}


def correct_protection(model, theta, theta0, delta, protected, projection, bounds, settings):
    """Fixed-base D-dagger correction, always replaying the nonlinear C."""
    Lc = bounds["protection_jacobian_lipschitz"]
    radius = settings["parameter_ball_radius"]
    base_error = float(np.linalg.norm(projection.linearization.value - protected))
    tangent_error = float(np.linalg.norm(projection.linearization.jvp(delta)))
    step_norm = float(np.linalg.norm(delta))
    envelope = base_error + tangent_error + 0.5 * Lc * step_norm**2
    contraction_upper = Lc * (step_norm + 2.0 * envelope)
    movement_upper = float(np.linalg.norm(theta - theta0)) + step_norm + 2.0 * envelope
    record = {
        "base_protection_error": base_error,
        "linear_tangent_error": tangent_error,
        "delta_norm": step_norm,
        "initial_protection_envelope": envelope,
        "normal_contraction_upper": contraction_upper,
        "full_movement_upper": movement_upper,
        "normal_history": [],
    }
    if contraction_upper > 0.5 or movement_upper > radius:
        record["status"] = "DOMAIN_REJECTED"
        return None, record
    dual = np.zeros(3, dtype=np.float64)
    normal = np.zeros(27, dtype=np.float64)
    for iteration in range(settings["max_normal_iterations"] + 1):
        candidate = theta + delta + normal
        if np.linalg.norm(candidate - theta0) > radius:
            record["status"] = "DOMAIN_REJECTED"
            return None, record
        observed = model.evaluate(candidate, (0,), "normal_correction")
        error = observed - protected
        measured = float(np.linalg.norm(error))
        record["normal_history"].append({
            "iteration": iteration,
            "theta": candidate.tolist(),
            "dual": dual.tolist(),
            "normal": normal.tolist(),
            "protection": observed.tolist(),
            "protection_residual_l2": measured,
        })
        if measured <= settings["protection_l2_tolerance"]:
            record.update({
                "status": "PROTECTION_MET",
                "normal_updates": iteration,
                "normal_norm": float(np.linalg.norm(normal)),
                "protection_residual_l2": measured,
                "theta_candidate": candidate.tolist(),
            })
            return candidate, record
        if iteration == settings["max_normal_iterations"]:
            break
        model.ledger.add("normal_correction_updates")
        dual -= error
        arithmetic = 128.0 * np.finfo(float).eps * (1.0 + np.linalg.norm(protected))
        if np.linalg.norm(dual) > 2.0 * envelope + arithmetic:
            record["status"] = "NUMERICAL_REJECTED"
            record["reason"] = "normal_dual_exceeded_declared_ball"
            return None, record
        normal = projection.normal(dual)
    record["status"] = "BUDGET_EXHAUSTED"
    record["reason"] = "normal_iteration_budget"
    return None, record


def solve(model, theta0, target, protected, settings):
    """All 27 coordinates are optimization variables; no fixed subspace B."""
    started = time.perf_counter()
    theta0 = vector(theta0, 27, "initial parameter").copy()
    target = vector(target, 3 * len(model.target_rows), "target").copy()
    protected = vector(protected, 3, "protected output").copy()
    theta = theta0.copy()
    history = []
    iterations = []
    damping_records = []
    initial_target_residual = None
    bounds = model.bounds(theta0, settings["parameter_ball_radius"])
    status = "BUDGET_EXHAUSTED"
    reason = "outer_iteration_budget"
    try:
        for outer in range(settings["max_outer_steps"] + 1):
            target_linear = model.linearize(theta, model.target_rows, "target")
            protection_linear = model.linearize(theta, (0,), "protection")
            require_same_snapshot(target_linear, protection_linear)
            error = target_linear.value - target
            hold_error = protection_linear.value - protected
            residual = float(np.linalg.norm(error))
            if initial_target_residual is None:
                initial_target_residual = residual
            hold = float(np.linalg.norm(hold_error))
            objective = 0.5 * float(error @ error)
            history.append({
                "accepted_steps": outer,
                "theta": theta.tolist(),
                "target": target_linear.value.tolist(),
                "protection": protection_linear.value.tolist(),
                "target_residual_l2": residual,
                "protection_residual_l2": hold,
                "objective": objective,
                "physical_edit_norm": float(np.linalg.norm(theta - theta0)),
                "snapshot": target_linear.snapshot,
            })
            if (
                residual <= settings["target_l2_tolerance"]
                and hold <= settings["protection_l2_tolerance"]
            ):
                status, reason = "TARGET_MET", "actual_target_and_protection"
                break
            if outer == settings["max_outer_steps"]:
                break
            projection = Projection(protection_linear, settings)
            gradient = target_linear.vjp(error)
            projected_gradient = projection.project(gradient)
            projected_norm = float(np.linalg.norm(projected_gradient))
            history[-1]["projected_gradient_l2"] = projected_norm
            if projected_norm <= settings["stationary_projected_gradient_tolerance"]:
                status, reason = "STATIONARY_UNSOLVED", "boundary_residual_remains"
                break
            # The existing target gate above handles a zero initial residual.
            # No damping floor, alternate step, retry or changed budget is used.
            model.ledger.add("adaptive_damping_evaluations")
            base_damping = float(settings["search_damping"])
            damping_record = {
                "outer_iteration": outer,
                "mu0": base_damping,
                "initial_residual_l2": initial_target_residual,
                "current_residual_l2": residual,
                "residual_ratio": None,
                "mu_used": None,
                "positive_subnormal_damping": False,
                "used_in_cg": False,
                "status": "NOT_EVALUATED",
            }
            damping_records.append(damping_record)
            if (
                not np.isfinite(initial_target_residual) or initial_target_residual <= 0.0
                or not np.isfinite(residual) or not np.isfinite(base_damping)
                or base_damping <= 0.0
            ):
                damping_record["status"] = "INVALID_DAMPING_INPUT"
                status, reason = "NUMERICAL_REJECTED", "adaptive_damping_invalid_input"
                break
            residual_ratio = residual / initial_target_residual
            actual_damping = base_damping * min(1.0, residual_ratio)
            damping_record["residual_ratio"] = residual_ratio if np.isfinite(residual_ratio) else None
            damping_record["mu_used"] = actual_damping if np.isfinite(actual_damping) else None
            damping_record["positive_subnormal_damping"] = bool(
                np.isfinite(actual_damping) and 0.0 < actual_damping < np.finfo(float).tiny
            )
            if not np.isfinite(residual_ratio) or not np.isfinite(actual_damping) or actual_damping <= 0.0:
                damping_record["status"] = "NONFINITE_OR_NONPOSITIVE_DAMPING"
                status, reason = "NUMERICAL_REJECTED", "adaptive_damping_nonfinite_or_nonpositive"
                break
            damping_record["status"] = "FINITE_POSITIVE"
            damping_record["used_in_cg"] = True
            current_settings = dict(settings)
            current_settings["search_damping"] = actual_damping
            step, cg = projected_cg(target_linear, projection, gradient, current_settings)
            entry = {
                "outer_iteration": outer,
                "theta_before": theta.tolist(),
                "target_before": target_linear.value.tolist(),
                "protection_before": protection_linear.value.tolist(),
                "gradient": gradient.tolist(),
                "objective_before": objective,
                "projected_gradient_l2": projected_norm,
                "protection_gram_eigenvalues": projection.eigenvalues.tolist(),
                "protection_gram_asymmetry": projection.asymmetry,
                "cg": cg,
                "damping": dict(damping_record),
                "line_search": [],
            }
            iterations.append(entry)
            if step is None:
                status, reason = "NUMERICAL_REJECTED", cg["reason"]
                break
            entry["raw_step"] = step.tolist()
            derivative = float(gradient @ step)
            entry["gradient_dot_step"] = derivative
            accepted = False
            for trial in range(settings["max_backtracks"]):
                model.ledger.add("line_search_trials")
                alpha = settings["backtrack_factor"] ** trial
                candidate, line = correct_protection(
                    model, theta, theta0, alpha * step, protected,
                    projection, bounds, settings,
                )
                line["trial"] = trial
                line["alpha"] = alpha
                entry["line_search"].append(line)
                if candidate is None:
                    continue
                observed = model.evaluate(candidate, model.target_rows, "armijo_target")
                after_error = observed - target
                after_objective = 0.5 * float(after_error @ after_error)
                right = objective + settings["armijo_factor"] * alpha * derivative
                slack = (
                    settings["armijo_arithmetic_slack_factor"]
                    * np.finfo(float).eps
                    * (1.0 + float(np.linalg.norm(target)))
                    * (residual + float(np.linalg.norm(after_error)))
                )
                line.update({
                    "target": observed.tolist(),
                    "target_residual_l2": float(np.linalg.norm(after_error)),
                    "objective_after": after_objective,
                    "armijo_right_side": right,
                    "armijo_arithmetic_slack": slack,
                })
                if after_objective <= right + slack:
                    theta = candidate
                    accepted = True
                    line["status"] = "ACCEPTED"
                    entry["accepted_trial"] = trial
                    entry["theta_after"] = theta.tolist()
                    model.ledger.add("accepted_steps")
                    break
                line["status"] = "ARMIJO_REJECTED"
            if not accepted:
                statuses = {line["status"] for line in entry["line_search"]}
                status = "DOMAIN_REJECTED" if statuses == {"DOMAIN_REJECTED"} else "BUDGET_EXHAUSTED"
                reason = "no_candidate_met_gates_within_backtrack_budget"
                break
    except SnapshotMismatch as error:
        status, reason = "STALE_LINEARIZATION", str(error)
    except BudgetExceeded as error:
        status, reason = "BUDGET_EXHAUSTED", str(error)
    except (ValueError, np.linalg.LinAlgError, FloatingPointError) as error:
        status, reason = "NUMERICAL_REJECTED", str(error)
    return {
        "status": status,
        "reason": reason,
        "theta": theta.tolist(),
        "all_parameter_coordinates": 27,
        "fixed_intervention_basis": None,
        "bounds": bounds,
        "history": history,
        "iterations": iterations,
        "accepted_steps": sum("theta_after" in row for row in iterations),
        "initial_target_residual_l2": initial_target_residual,
        "damping_schedule": {
            "rule": "mu0 * min(1, current_residual_l2 / initial_residual_l2)",
            "mu0": settings["search_damping"],
            "history": damping_records,
            "failure_policy": "No floor, clipping beyond the declared min(1,ratio), alternate target, retry or larger budget.",
        },
        "wall_seconds": time.perf_counter() - started,
    }
