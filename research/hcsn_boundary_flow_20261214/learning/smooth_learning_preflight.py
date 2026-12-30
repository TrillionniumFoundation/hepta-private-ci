"""Frozen full-trajectory checks before the new four-parameter learning run.

No heldout target is used. Differences call the actual six-Newton primal
program; they do not differentiate a clean ideal-inverse replacement.
"""
import copy
import time

import numpy as np

from smooth_learning_core import SharedSmoothFlow, normalized_from_theta, theta_from_normalized


def verify(protocol):
    started = time.perf_counter()
    model = SharedSmoothFlow(protocol)
    panel = protocol["panels"]["train"]
    target = model.evaluate(protocol["teacher_theta"], panel)["observed"]
    parameters = normalized_from_theta(protocol["student_initial_theta"])
    initial = model.evaluate(theta_from_normalized(parameters), panel, target, "both")
    spec = protocol["initial_gradient_check"]
    epsilon = spec["normalized_parameter_central_step"]
    parameter_fd, jacobian_fd = [], []
    for index in range(4):
        plus, minus = parameters.copy(), parameters.copy()
        plus[index] += epsilon
        minus[index] -= epsilon
        upper = model.evaluate(theta_from_normalized(plus), panel, target)
        lower = model.evaluate(theta_from_normalized(minus), panel, target)
        parameter_fd.append((upper["mse"] - lower["mse"]) / (2 * epsilon))
        jacobian_fd.append((upper["residual"] - lower["residual"]) / (2 * epsilon))
    parameter_fd = np.asarray(parameter_fd)
    jacobian_fd = np.stack(jacobian_fd, axis=1)
    # Only sample zero changes in the initial-coordinate test. Its single
    # sample loss is divided by full batch size to match the full objective.
    sample = {"physical_initial_state": [panel["physical_initial_state"][0]],
              "drive_by_step": np.asarray(panel["drive_by_step"])[:, :1].tolist(),
              "message_noise": [panel["message_noise"][0]]}
    initial_fd = []
    epsilon_state = spec["physical_initial_central_step"]
    for index in range(4 * len(protocol["graph"])):
        plus, minus = copy.deepcopy(sample), copy.deepcopy(sample)
        plus["physical_initial_state"][0][index] += epsilon_state
        minus["physical_initial_state"][0][index] -= epsilon_state
        upper = model.evaluate(theta_from_normalized(parameters), plus, target[:, :1])
        lower = model.evaluate(theta_from_normalized(parameters), minus, target[:, :1])
        initial_fd.append((upper["mse"] - lower["mse"]) /
                          (2 * epsilon_state * len(panel["physical_initial_state"])))
    initial_fd = np.asarray(initial_fd)
    errors = {"forward_vs_adjoint": float(np.max(np.abs(initial["forward_gradient"] - initial["adjoint_gradient"]))),
              "all_four_parameter_gradients_vs_primal_central": float(np.max(np.abs(parameter_fd - initial["adjoint_gradient"]))),
              "complete_residual_jacobian_vs_primal_central": float(np.max(np.abs(jacobian_fd - initial["jacobian"]))),
              "all_eight_initial_physical_gradients_vs_primal_central": float(np.max(np.abs(
                  initial_fd - initial["initial_physical_gradient"][0])))}
    checks = {"forward_vs_adjoint": errors["forward_vs_adjoint"] <= spec["forward_vs_adjoint_absolute_tolerance"],
              "all_four_parameter_gradients": errors["all_four_parameter_gradients_vs_primal_central"] <= spec["parameter_gradient_absolute_tolerance"],
              "complete_residual_jacobian": errors["complete_residual_jacobian_vs_primal_central"] <= spec["residual_jacobian_absolute_tolerance"],
              "all_eight_initial_physical_gradients": errors["all_eight_initial_physical_gradients_vs_primal_central"] <= spec["initial_gradient_absolute_tolerance"]}
    return {"schema": "hcsn-smooth-learning-preflight-v1", "checks": checks, "pass": all(checks.values()),
            "errors": errors, "normalized_parameter_forward_gradient": initial["forward_gradient"].tolist(),
            "normalized_parameter_adjoint_gradient": initial["adjoint_gradient"].tolist(),
            "normalized_parameter_central_gradient": parameter_fd.tolist(),
            "initial_physical_adjoint_gradient_sample0": initial["initial_physical_gradient"][0].tolist(),
            "initial_physical_central_gradient_sample0": initial_fd.tolist(),
            "initial_train_mse": initial["mse"], "counts": model.counters(),
            "seconds": time.perf_counter() - started,
            "scope": "Frozen new task, four normalized parameters and all eight physical initial coordinates of sample0; no learning updates and no heldout targets."}
