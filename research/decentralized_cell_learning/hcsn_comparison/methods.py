"""Explicit whole-sequence adjoint and one shared L-BFGS/Armijo implementation."""
import math

import numpy as np
import tangent

from meter import BudgetExhausted


def gradient(task, theta, trace, route, meter, role):
    tangent.check_problem(task)
    if (trace.problem_identity != task.identity or trace.sources != tangent.LOADED_SOURCES
            or not np.array_equal(trace.theta, theta)
            or trace.identity != tangent.trace_identity(trace)):
        raise ValueError("stale or modified gradient trace")
    residual = trace.predictions - task.goals
    meter.add(role, scalar_loss_gradients=1)
    if route == "forward":
        if trace.jacobian is None:
            raise ValueError("forward route requires the actual forward sensitivities")
        result = 2 * trace.jacobian.reshape(-1, 6).T @ residual.ravel()
    elif route == "reverse":
        if trace.jacobian is not None:
            raise ValueError("reverse route must not construct forward sensitivities")
        adjoint = np.zeros(3)
        result = np.zeros((3, 2))
        meter.add(role, reverse_sweeps=1)
        for index in range(len(task.inputs) - 1, -1, -1):
            row = np.r_[task.inputs[index], 1.0]
            a, b, observation, _ = tangent.local_jacobians(
                task.operator, trace.states[index + 1], row @ theta)
            adjoint += observation.T @ (task.head[:2] @ (2 * residual[index]))
            result += np.outer(row, b.T @ adjoint)
            adjoint = a.T @ adjoint
            meter.work.add(role, local_jacobians=1)
            meter.add(role, reverse_state_steps=1, reverse_matrix_vector_products=4,
                      reverse_parameter_outer_products=1)
        result = result.ravel()
    else:
        raise ValueError("unknown derivative route")
    if not np.isfinite(result).all():
        raise ArithmeticError("nonfinite scalar-loss gradient")
    return result


def lbfgs_direction(gradient_value, pairs, meter):
    q = gradient_value.copy()
    alphas = []
    for s, y, rho, _ in reversed(pairs):
        alpha = rho * float(s @ q)
        alphas.append(alpha)
        q -= alpha * y
    result = (pairs[-1][3] if pairs else 1.0) * q
    for (s, y, rho, _), alpha in zip(pairs, reversed(alphas)):
        beta = rho * float(y @ result)
        result += s * (alpha - beta)
    meter.add("training/lbfgs", pairs_used=len(pairs), two_loop_dot_products=2 * len(pairs))
    direction = -result
    if float(gradient_value @ direction) >= 0:
        pairs.clear()
        meter.add("training/lbfgs", direction_resets=1)
        direction = -gradient_value
    return direction


def lbfgs_update(task, theta, trace, value, pairs, meter, options):
    # This fixed experiment preserves both intercepts exactly. No general mask API.
    if not np.array_equal(task.retained_design, [[0.0, 0.0, 1.0]]):
        raise ValueError("the registered fixed-intercept experiment is required")
    direction = lbfgs_direction(value[:4], pairs, meter)
    length = float(np.linalg.norm(direction))
    if not np.isfinite(direction).all() or not math.isfinite(length):
        raise ArithmeticError("nonfinite L-BFGS direction")
    if length > options["trust_radius"]:
        direction *= options["trust_radius"] / length
    slope = float(value[:4] @ direction)
    decision = dict(accepted=False, reason="no_descent", loss_before=trace.loss,
                    loss_after=trace.loss, theta=theta, trials=[], directional_derivative=slope)
    if not math.isfinite(slope) or slope >= 0:
        return decision
    for attempt in range(options["maximum_halvings"] + 1):
        alpha = 2.0 ** (-attempt)
        candidate = theta.copy()
        candidate[:2] += alpha * direction.reshape(2, 2)
        try:
            actual = tangent.forward(task, candidate, meter.work, role="training/candidate_replay")
        except (ValueError, ArithmeticError) as error:
            decision["trials"].append(dict(alpha=alpha, accepted=False, reason=str(error)))
            continue
        required = max(options["minimum_resolved_improvement"],
                       64 * np.finfo(float).eps * max(1.0, trace.loss))
        accepted = bool(actual.loss <= trace.loss + options["armijo"] * alpha * slope
                        and trace.loss - actual.loss > required)
        decision["trials"].append(dict(alpha=alpha, actual_loss=actual.loss, accepted=accepted))
        if accepted:
            decision.update(accepted=True, reason="actual_free_run_decrease", theta=candidate,
                            loss_after=actual.loss, alpha=alpha)
            return decision
    decision["reason"] = "no_acceptable_free_run_decrease"
    return decision


def train(task, initial, method, meter, protocol):
    options = protocol["optimizer"]
    threshold = protocol["quality_gate"]["sum_squared_loss_at_most"]
    theta = np.array(initial, dtype=float, copy=True)
    history, pairs = [], []
    previous_theta = previous_gradient = None
    initial_loss = None
    reason = "update_budget"
    error_text = None
    meter.training = True
    try:
        for iteration in range(options["maximum_updates"]):
            route = "reverse" if method == "reverse_lbfgs" else "forward"
            trace = tangent.forward(task, theta, meter.work, role="training_linearization",
                                    linearize=route == "forward")
            if initial_loss is None:
                initial_loss = trace.loss
            if trace.loss <= threshold:
                reason = "quality_threshold"
                break
            if method == "forward_gn":
                decision = tangent.update(
                    task, theta, trace, meter.work,
                    damping=options["gn_damping"], trust_radius=options["trust_radius"],
                    armijo=options["armijo"], max_halvings=options["maximum_halvings"],
                    min_improvement=options["minimum_resolved_improvement"])
            else:
                value = gradient(task, theta, trace, route, meter, "training_gradient")
                if previous_theta is not None:
                    s = theta.ravel()[:4] - previous_theta.ravel()[:4]
                    y = value[:4] - previous_gradient
                    sy, ss, yy = float(s @ y), float(s @ s), float(y @ y)
                    meter.add("training/lbfgs", curvature_dot_products=3)
                    valid = (np.isfinite([sy, ss, yy]).all() and yy > 0
                             and sy > options["lbfgs_curvature_relative_threshold"] * math.sqrt(ss * yy))
                    if valid:
                        pairs.append((s, y, 1.0 / sy, sy / yy))
                        del pairs[:-options["lbfgs_history"]]
                        meter.add("training/lbfgs", pairs_inserted=1)
                    else:
                        meter.add("training/lbfgs", curvature_pairs_skipped=1)
                decision = lbfgs_update(task, theta, trace, value, pairs, meter, options)
                previous_theta = theta.copy()
                previous_gradient = value[:4].copy()
            decision["iteration"] = iteration
            history.append(decision)
            if not decision["accepted"]:
                reason = decision["reason"]
                break
            theta = decision["theta"]
            if decision["loss_after"] <= threshold:
                reason = "quality_threshold"
                break
    except (BudgetExhausted, ValueError, ArithmeticError) as error:
        reason = "rollout_budget" if isinstance(error, BudgetExhausted) else "numerical_failure"
        error_text = f"{type(error).__name__}: {error}"
    finally:
        meter.training = False
    return dict(theta=theta, history=history, initial_loss=initial_loss, stopping_reason=reason,
                error=error_text, accepted_updates=sum(x["accepted"] for x in history),
                lbfgs_pairs_retained=len(pairs))
