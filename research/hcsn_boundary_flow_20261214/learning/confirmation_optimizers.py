"""Frozen normalized-physical-coordinate optimizers for the new paired tasks.

The box-GN numerical rules are unchanged from the exploratory v1 algorithm.
Only the prospective common training-quality stopping rule is new. Adam is
ordinary projected Adam using the exact reverse discrete adjoint, not a
surrogate or forward gradient. Neither method receives heldout observations.
"""
import time

import numpy as np

from box_qp import solve_box_qp
from shared_identification_core import theta_from_normalized


def quality(loss, baseline, gate):
    return bool(np.isfinite(loss) and loss <= gate["normalized_mse_max"]
                and loss <= baseline * gate["fraction_of_initial_mse_max"])


class TrainingObjective:
    def __init__(self, model, panel, target, lower, upper):
        self.model, self.panel, self.target = model, panel, target
        self.lower, self.upper = lower, upper
        self.calls = 0

    def evaluate(self, parameters, mode):
        if (parameters.shape != (3,) or not np.isfinite(parameters).all()
                or np.any(parameters < self.lower) or np.any(parameters > self.upper)):
            raise ValueError("normalized physical parameter box")
        result = self.model.evaluate(theta_from_normalized(parameters), self.panel, self.target, mode)
        self.calls += 1
        return result


def adam(objective, parameters, current, spec, gate, started, expired, checkpoint):
    baseline = current["mse"]
    first_gate = {"iteration": 0, "seconds": time.perf_counter() - started} if quality(baseline, baseline, gate) else None
    first_moment, second_moment = np.zeros(3), np.zeros(3)
    beta1, beta2 = spec["betas"]
    history = []
    for iteration in range(1, spec["maximum_updates"] + 1):
        if first_gate is not None or expired():
            break
        round_start = time.perf_counter()
        gradient = current["adjoint_gradient"]
        first_moment = beta1 * first_moment + (1 - beta1) * gradient
        second_moment = beta2 * second_moment + (1 - beta2) * gradient**2
        if not np.isfinite(first_moment).all() or not np.isfinite(second_moment).all():
            raise ValueError("nonfinite Adam moments")
        rate = spec["learning_rate"] if iteration <= 80 else spec["learning_rate_after_update80"]
        direction = -rate * (first_moment / (1 - beta1**iteration)) / (
            np.sqrt(second_moment / (1 - beta2**iteration)) + spec["epsilon"])
        candidate_parameters = np.clip(parameters + direction, objective.lower, objective.upper)
        actual_direction = candidate_parameters - parameters
        candidate = objective.evaluate(candidate_parameters, "adjoint")
        elapsed = time.perf_counter() - started
        if quality(candidate["mse"], baseline, gate):
            first_gate = {"iteration": iteration, "seconds": elapsed}
        record = {"iteration": iteration, "pre_update_train_mse": current["mse"],
                  "post_update_train_mse": candidate["mse"], "learning_rate": rate,
                  "adjoint_gradient": gradient.tolist(), "first_moment": first_moment.tolist(),
                  "second_moment": second_moment.tolist(), "normalized_step": actual_direction.tolist(),
                  "post_update_normalized_parameters": candidate_parameters.tolist(),
                  "post_update_theta": theta_from_normalized(candidate_parameters).tolist(),
                  "projection_active": bool(np.any(candidate_parameters != parameters + direction)),
                  "candidate_evaluations_with_adjoint": 1,
                  "train_gate_pass": first_gate is not None,
                  "iteration_seconds": time.perf_counter() - round_start, "elapsed_seconds": elapsed}
        parameters, current = candidate_parameters, candidate
        history.append(record)
        checkpoint("adjoint_adam_iteration", record)
    return parameters, current, history, first_gate


def box_gn(objective, parameters, current, spec, gate, started, expired, checkpoint):
    damping, radius = spec["initial_damping"], spec["initial_radius"]
    baseline = current["mse"]
    first_gate = {"iteration": 0, "seconds": time.perf_counter() - started} if quality(baseline, baseline, gate) else None
    history = []
    for iteration in range(1, spec["outer_iterations"] + 1):
        if first_gate is not None or expired():
            break
        round_start, calls_before = time.perf_counter(), objective.calls
        residual, jacobian = current["residual"], current["jacobian"]
        normal, gradient = jacobian.T @ jacobian, jacobian.T @ residual
        diagonal = np.maximum(np.diag(normal), spec["normal_diagonal_floor"])
        loss = current["mse"]
        projected = parameters - np.clip(parameters - gradient, objective.lower, objective.upper)
        projected_norm = float(np.max(np.abs(projected)))
        accepted, no_op, trials = False, False, []
        damping_start, radius_start = damping, radius
        if projected_norm <= spec["projected_half_gradient_noop_tolerance"]:
            no_op = True
        else:
            for attempt in range(1, spec["maximum_attempts_per_iteration"] + 1):
                if expired():
                    break
                trial_start = time.perf_counter()
                lower = np.maximum(objective.lower - parameters, -radius)
                upper = np.minimum(objective.upper - parameters, radius)
                if np.any(lower > 0) or np.any(upper < 0):
                    raise ValueError("zero must remain a feasible trust step")
                direction, qp = solve_box_qp(normal + damping * np.diag(diagonal), gradient,
                                             lower, upper, spec["qp_feasibility_tolerance"],
                                             spec["qp_projected_kkt_tolerance"])
                candidate_parameters = np.clip(parameters + direction, objective.lower, objective.upper)
                direction = candidate_parameters - parameters
                prediction = float(-2 * gradient @ direction - direction @ normal @ direction)
                record = {"attempt": attempt, "damping": damping, "radius": radius,
                          "normalized_step": direction.tolist(),
                          "theta": theta_from_normalized(candidate_parameters).tolist(),
                          "predicted_mse_decrease": prediction, "qp": qp,
                          "candidate_evaluated_with_derivatives": False, "accepted": False}
                ratio = None
                if np.isfinite(prediction) and prediction > 0:
                    candidate = objective.evaluate(candidate_parameters, "forward")
                    actual = loss - candidate["mse"]
                    ratio = actual / prediction
                    accepted = bool(np.isfinite(ratio) and ratio >= spec["acceptance_ratio_min"])
                    record.update(candidate_evaluated_with_derivatives=True, train_mse=candidate["mse"],
                                  actual_mse_decrease=actual, actual_over_predicted=ratio, accepted=accepted)
                old_radius = radius
                if ratio is None or ratio < spec["poor_ratio"]:
                    radius = max(spec["minimum_radius"], radius * spec["poor_radius_factor"])
                    damping = min(spec["maximum_damping"], damping * spec["poor_damping_factor"])
                elif ratio > spec["good_ratio"]:
                    damping = max(spec["minimum_damping"], damping * spec["good_damping_factor"])
                    if np.max(np.abs(direction)) >= spec["trust_boundary_fraction"] * old_radius:
                        radius = min(spec["maximum_radius"], old_radius * spec["good_boundary_radius_factor"])
                record.update(radius_after=radius, damping_after=damping,
                              seconds_including_qp_and_derivatives=time.perf_counter() - trial_start)
                trials.append(record)
                if accepted:
                    parameters, current = candidate_parameters, candidate
                    break
        elapsed = time.perf_counter() - started
        if quality(current["mse"], baseline, gate):
            first_gate = {"iteration": iteration, "seconds": elapsed}
        record = {"iteration": iteration, "pre_update_train_mse": loss,
                  "post_update_train_mse": current["mse"],
                  "post_update_theta": theta_from_normalized(parameters).tolist(),
                  "post_update_normalized_parameters": parameters.tolist(),
                  "projected_half_gradient_infinity": projected_norm,
                  "damping_before": damping_start, "damping_after": damping,
                  "radius_before": radius_start, "radius_after": radius,
                  "accepted_update": accepted, "stationary_noop": no_op,
                  "retained_original_parameters": not accepted, "trials": trials,
                  "candidate_evaluations_including_derivatives": objective.calls - calls_before,
                  "train_gate_pass": first_gate is not None,
                  "iteration_seconds": time.perf_counter() - round_start, "elapsed_seconds": elapsed}
        history.append(record)
        checkpoint("box_gn_iteration", record)
    return parameters, current, history, first_gate
