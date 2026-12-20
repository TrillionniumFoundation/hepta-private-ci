"""Small convex conditional-moment and expected-value critics; frozen decoder."""
import math

import numpy as np

from freeze_decisions import need
from critic_inference import decide, features

CRITIC_PLAN_SHA256 = "522f1c246f57149b8f28da6e713218c727ed193cc7fc4d8856b59a91983164da"


def arrays(x, target, regularization):
    x, target = np.asarray(x, dtype=np.float64), np.asarray(target, dtype=np.float64)
    need(x.ndim == 2 and x.shape[0] > 0 and x.shape[1] > 0 and target.shape == (x.shape[0],), "fit shape")
    need(np.isfinite(x).all() and np.isfinite(target).all(), "finite fitting data")
    need(math.isfinite(regularization) and regularization > 0, "positive ridge")
    return x, target


def moment_value_gradient_hessian(x, target, weight, regularization):
    logits = x@weight
    with np.errstate(over="ignore", invalid="ignore"):
        moments = np.exp(logits)
        value = np.mean(moments-target*logits)+regularization*np.dot(weight, weight)/2
        gradient = x.T@(moments-target)/len(target)+regularization*weight
        hessian = (x.T*moments)@x/len(target)+regularization*np.eye(x.shape[1])
    return float(value), gradient, hessian


def fit_log_moment(x, target, regularization, tolerance=1e-10, max_iterations=100):
    x, target = arrays(x, target, regularization)
    need((target > 0).all(), "positive conditional-moment labels")
    weight = np.zeros(x.shape[1], dtype=np.float64)
    history = []
    for iteration in range(max_iterations+1):
        value, gradient, hessian = moment_value_gradient_hessian(x, target, weight, regularization)
        residual = float(np.linalg.norm(gradient))
        need(math.isfinite(value) and math.isfinite(residual) and np.isfinite(hessian).all(), "nonfinite Newton state")
        history.append({"iteration": iteration, "objective": value, "gradient_norm": residual})
        if residual <= tolerance:
            return {"weights": weight.tolist(), "regularization": regularization,
                    "objective": value, "gradient_norm": residual, "iterations": iteration,
                    "distance_diagnostic": residual/regularization,
                    "objective_gap_diagnostic": residual*residual/(2*regularization),
                    "diagnostics_are_strict_real_bounds": False, "history": history,
                    "solver": "damped Newton, Armijo or roundoff-scale residual improvement; all coefficients regularized"}
        need(iteration < max_iterations, "Newton iteration limit")
        direction = np.linalg.solve(hessian, gradient)
        decrease = float(gradient@direction)
        need(decrease > 0 and np.isfinite(direction).all(), "Newton descent direction")
        step = 1.0
        accepted = False
        for _ in range(60):
            trial = weight-step*direction
            trial_value, trial_gradient, _ = moment_value_gradient_hessian(x, target, trial, regularization)
            roundoff_scale = 8*np.finfo(np.float64).eps*max(1.0, abs(value))
            armijo = math.isfinite(trial_value) and trial_value <= value-1e-4*step*decrease
            residual_improvement = (decrease <= roundoff_scale and math.isfinite(trial_value)
                                    and trial_value <= value+roundoff_scale
                                    and np.linalg.norm(trial_gradient) < residual*(1-1e-4*step))
            if armijo or residual_improvement:
                weight = trial
                history[-1]["accepted_step"] = step
                history[-1]["acceptance"] = "armijo" if armijo else "roundoff_scale_residual_improvement"
                accepted = True
                break
            step /= 2
        need(accepted, "Newton line search failed")
    raise AssertionError("unreachable fit loop")


def fit_expected_value(x, target, regularization):
    x, target = arrays(x, target, regularization)
    weight = np.linalg.solve(x.T@x/len(target)+regularization*np.eye(x.shape[1]), x.T@target/len(target))
    error = x@weight-target
    gradient = x.T@error/len(target)+regularization*weight
    residual = float(np.linalg.norm(gradient))
    return {"weights": weight.tolist(), "regularization": regularization,
            "objective": float(np.dot(error, error)/(2*len(target))+regularization*np.dot(weight, weight)/2),
            "gradient_norm": residual, "distance_diagnostic": residual/regularization,
            "objective_gap_diagnostic": residual*residual/(2*regularization),
            "diagnostics_are_strict_real_bounds": False,
            "solver": "linear ridge normal equation; mean squared error divided by two"}
