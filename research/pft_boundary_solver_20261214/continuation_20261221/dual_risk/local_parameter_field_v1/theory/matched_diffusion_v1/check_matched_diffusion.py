#!/usr/bin/env python3
"""Deterministic quadrature audit of a matched-diffusion FBSDE subclass.

No model, dataset, network service, random sampling, or parameter installation.
The quadrature refinements are numerical checks, not interval enclosures.
"""
import argparse
import hashlib
import itertools
import json
import math
from functools import lru_cache
from pathlib import Path
import time

import numpy as np
import scipy
from scipy.optimize import brentq
from scipy.special import expit, logsumexp, roots_hermitenorm


@lru_cache(maxsize=32)
def rule(order, dimension):
    nodes, weights = roots_hermitenorm(order)
    keep = weights > 0
    nodes, weights = nodes[keep], weights[keep]
    indices = np.array(list(itertools.product(range(len(nodes)), repeat=dimension)))
    points = nodes[indices]
    log_weights = np.log(weights[indices]).sum(axis=1)
    log_weights -= 0.5 * dimension * np.log(2.0 * np.pi)
    return points, log_weights


class Matched:
    def __init__(self, gram, margins, signs):
        self.gram = np.asarray(gram, dtype=float)
        self.inverse = np.linalg.inv(self.gram)
        self.margins = np.asarray(margins, dtype=float)
        self.signs = np.asarray(signs, dtype=float)
        self.dimension = len(self.margins)
        np.linalg.cholesky(self.gram)

    def loss(self, values):
        signed = self.signs * (self.margins + np.sqrt(2.0) * values)
        probability_error = expit(-signed)
        losses = np.logaddexp(0.0, -signed).sum(axis=-1)
        gradient = -np.sqrt(2.0) * self.signs * probability_error
        diagonal = 2.0 * probability_error * (1.0 - probability_error)
        return losses, gradient, diagonal

    def mode(self, state, horizon, multiplier):
        state = np.asarray(state, dtype=float)
        point = state.copy()
        def objective(value):
            offset = value - state
            return float(offset @ self.inverse @ offset / (2.0 * horizon)
                         + multiplier * self.loss(value)[0])
        for iteration in range(100):
            _, gradient, diagonal = self.loss(point)
            derivative = self.inverse @ (point - state) / horizon + multiplier * gradient
            hessian = self.inverse / horizon + multiplier * np.diag(diagonal)
            if np.linalg.norm(derivative, ord=np.inf) < 2e-13:
                break
            step = np.linalg.solve(hessian, derivative)
            fraction = 1.0
            old = objective(point)
            for backtrack in range(50):
                candidate = point - fraction * step
                if objective(candidate) <= old - 1e-4 * fraction * derivative @ step + 2e-14:
                    break
                fraction *= 0.5
            point = candidate
        else:
            raise RuntimeError("Posterior mode failed to converge")
        return point, hessian

    def evaluate(self, state, horizon, epsilon, multiplier, order=96, keep_nodes=False):
        state = np.asarray(state, dtype=float)
        mode, curvature = self.mode(state, horizon, multiplier)
        proposal_covariance = epsilon * np.linalg.inv(curvature)
        proposal_factor = np.linalg.cholesky(proposal_covariance)
        nodes, log_weights = rule(order, self.dimension)
        points = mode + nodes @ proposal_factor.T
        losses, gradients, diagonals = self.loss(points)
        offsets = points - state
        base_quadratic = np.einsum("ni,ij,nj->n", offsets, self.inverse, offsets)
        log_ratio = 0.5 * (np.linalg.slogdet(proposal_covariance)[1]
                          - np.linalg.slogdet(epsilon * horizon * self.gram)[1])
        log_ratio = (log_ratio - base_quadratic / (2 * epsilon * horizon)
                     + np.square(nodes).sum(axis=1) / 2 - multiplier * losses / epsilon)
        log_z = float(logsumexp(log_weights + log_ratio))
        weights = np.exp(log_weights + log_ratio - log_z)
        mean = weights @ points
        centered = points - mean
        covariance = (centered.T * weights) @ centered
        mean_loss = float(weights @ losses)
        variance_loss = float(weights @ np.square(losses - mean_loss))
        mean_gradient = weights @ gradients
        centered_gradient = gradients - mean_gradient
        covariance_gradient = (centered_gradient.T * weights) @ centered_gradient
        value_gradient = multiplier * mean_gradient
        value_hessian = (multiplier * np.diag(weights @ diagonals)
                         - multiplier ** 2 * covariance_gradient / epsilon)
        score_gradient = self.inverse @ (state - mean) / horizon
        score_hessian = (self.inverse / horizon
                         - self.inverse @ covariance @ self.inverse / (epsilon * horizon ** 2))
        value_time = (-epsilon * self.dimension / (2 * horizon)
                      + float(weights @ base_quadratic) / (2 * horizon ** 2))
        control = -self.gram @ value_gradient
        hjb = (value_time + epsilon * np.trace(self.gram @ value_hessian) / 2
               - value_gradient @ self.gram @ value_gradient / 2)
        result = {
            "epsilon": epsilon, "lambda": multiplier, "order": order,
            "state": state.tolist(), "remaining_time": horizon,
            "log_partition": log_z, "value": -epsilon * log_z,
            "mean_loss": mean_loss, "loss_variance": variance_loss,
            "mean_joint_label_probability": float(weights @ np.exp(-losses)),
            "terminal_mean": mean.tolist(), "terminal_covariance": covariance.tolist(),
            "control": control.tolist(), "value_gradient": value_gradient.tolist(),
            "value_hessian": value_hessian.tolist(), "value_time_derivative": value_time,
            "energy_from_terminal_entropy": -epsilon * log_z - multiplier * mean_loss,
            "lambda_loss_derivative": -variance_loss / epsilon,
            "score_gradient_residual": float(np.max(np.abs(value_gradient - score_gradient))),
            "score_hessian_residual": float(np.max(np.abs(value_hessian - score_hessian))),
            "hjb_residual": float(hjb),
            "quadrature_weight_residual": abs(float(weights.sum()) - 1.0),
        }
        if keep_nodes:
            return result, points, weights
        return result


def compare_orders(model, state, horizon, epsilon, multiplier, low, high):
    result = model.evaluate(state, horizon, epsilon, multiplier, high)
    coarse = model.evaluate(state, horizon, epsilon, multiplier, low)
    keys = ["value", "mean_loss", "energy_from_terminal_entropy", "lambda_loss_derivative"]
    result["quadrature_refinement_max_abs_difference"] = max(abs(result[k] - coarse[k]) for k in keys)
    return result


def boundary(model, epsilon, alpha, horizon=0.8):
    def residual(multiplier):
        return model.evaluate([0.0], horizon, epsilon, multiplier)["mean_loss"] - alpha
    upper = 1.0
    while residual(upper) > 0:
        upper *= 2
        if upper > 2 ** 20:
            raise RuntimeError("Multiplier bracket failed")
    multiplier = brentq(residual, 0.0, upper, xtol=2e-12, rtol=2e-14)
    result = compare_orders(model, [0.0], horizon, epsilon, multiplier, 64, 128)
    result["alpha"] = alpha
    result["boundary_residual"] = abs(result["mean_loss"] - alpha)
    return result


def check_derivatives(model, epsilon, multiplier, state=0.17, horizon=0.57):
    result = model.evaluate([state], horizon, epsilon, multiplier, 128)
    step = 2e-4
    def value(x, remaining, lam):
        return model.evaluate([x], remaining, epsilon, lam, 128)
    left, right = value(state - step, horizon, multiplier), value(state + step, horizon, multiplier)
    short, long = value(state, horizon - step, multiplier), value(state, horizon + step, multiplier)
    grad_fd = (right["value"] - left["value"]) / (2 * step)
    hess_fd = (right["value"] - 2 * result["value"] + left["value"]) / step ** 2
    time_fd = -(long["value"] - short["value"]) / (2 * step)
    a, b = value(state, horizon, multiplier - step), value(state, horizon, multiplier + step)
    lambda_fd = (b["mean_loss"] - a["mean_loss"]) / (2 * step)
    gamma = model.gram[0, 0]
    matched = time_fd + epsilon * gamma * hess_fd / 2 - gamma * grad_fd ** 2 / 2
    mismatch_factor = 1.6
    mismatched = time_fd + mismatch_factor * epsilon * gamma * hess_fd / 2 - gamma * grad_fd ** 2 / 2
    return {
        "epsilon": epsilon, "lambda": multiplier, "finite_difference_step": step,
        "gradient_error": abs(grad_fd - result["value_gradient"][0]),
        "hessian_error": abs(hess_fd - result["value_hessian"][0][0]),
        "time_derivative_error": abs(time_fd - result["value_time_derivative"]),
        "lambda_derivative_error": abs(lambda_fd - result["lambda_loss_derivative"]),
        "matched_hjb_finite_difference_residual": matched,
        "mismatched_hjb_finite_difference_residual": mismatched,
        "mismatch_covariance_factor": mismatch_factor,
        "predicted_mismatch_residual": (mismatch_factor - 1) * epsilon * gamma * result["value_hessian"][0][0] / 2,
    }


def path_check(model, epsilon=0.2, multiplier=1.3, horizon=0.8, time_order=12):
    initial, terminal, terminal_weights = model.evaluate([0.0], horizon, epsilon, multiplier, 48, True)
    bridge_nodes, bridge_log_weights = rule(16, 1)
    bridge_weights = np.exp(bridge_log_weights)
    times, time_weights = np.polynomial.legendre.leggauss(time_order)
    total_energy = 0.0
    martingale = None
    gamma = model.gram[0, 0]
    for time_point, time_weight in zip((times + 1) * horizon / 2, time_weights * horizon / 2):
        fraction = time_point / horizon
        variance = epsilon * gamma * time_point * (horizon - time_point) / horizon
        states = fraction * terminal[:, 0, None] + np.sqrt(variance) * bridge_nodes[:, 0]
        weights = terminal_weights[:, None] * bridge_weights
        controls = np.empty_like(states)
        for index in np.ndindex(states.shape):
            controls[index] = model.evaluate([states[index]], horizon - time_point, epsilon, multiplier, 48)["control"][0]
        total_energy += time_weight * float((weights * controls ** 2 / (2 * gamma)).sum())
    time_point = horizon / 2
    states = terminal[:, 0, None] / 2 + np.sqrt(epsilon * gamma * horizon / 4) * bridge_nodes[:, 0]
    expectations = np.empty_like(states)
    for index in np.ndindex(states.shape):
        expectations[index] = model.evaluate([states[index]], time_point, epsilon, multiplier, 48)["value_gradient"][0]
    martingale = float((terminal_weights[:, None] * bridge_weights * expectations).sum())
    return {
        "epsilon": epsilon, "lambda": multiplier, "time_order": time_order,
        "terminal_order": 48, "bridge_order": 16,
        "energy_integrated_along_optimal_paths": total_energy,
        "energy_from_terminal_entropy": initial["energy_from_terminal_entropy"],
        "energy_identity_error": abs(total_energy - initial["energy_from_terminal_entropy"]),
        "midpoint_adjoint_expectation": martingale,
        "initial_adjoint": initial["value_gradient"][0],
        "adjoint_martingale_residual": abs(martingale - initial["value_gradient"][0]),
        "method": "terminal Gibbs quadrature plus exact conditional Brownian bridge and time Gauss-Legendre quadrature",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("RESULTS.json"))
    args = parser.parse_args()
    started = time.perf_counter()
    scalar = Matched([[1.4]], [-0.4], [1.0])
    horizon, alpha = 0.8, 0.2
    target = (-np.log(np.expm1(alpha)) - scalar.margins[0]) / np.sqrt(2.0)
    det_lambda = -target / (horizon * scalar.gram[0, 0] * scalar.loss(np.array([target]))[1][0])
    deterministic_energy = target ** 2 / (2 * scalar.gram[0, 0] * horizon)
    boundaries = [boundary(scalar, eps, alpha, horizon) for eps in [0.5, 0.2, 0.08, 0.02, 0.005, 0.001]]
    for item in boundaries:
        item["terminal_mean_error_to_deterministic"] = abs(item["terminal_mean"][0] - target)
        item["lambda_error_to_deterministic"] = abs(item["lambda"] - det_lambda)
        item["energy_error_to_deterministic"] = abs(item["energy_from_terminal_entropy"] - deterministic_energy)
    grid = [compare_orders(scalar, [0.0], horizon, eps, lam, 64, 128)
            for eps in [0.05, 0.2, 0.7] for lam in [0.0, 0.2, 1.3, 5.0]]
    derivatives = [check_derivatives(scalar, eps, lam) for eps in [0.05, 0.2, 0.7] for lam in [0.2, 1.3, 5.0]]
    coupled = Matched([[1.0, 0.35], [0.35, 1.2]], [-0.4, 0.2], [1.0, -1.0])
    diagonal = Matched(np.diag(np.diag(coupled.gram)), coupled.margins, coupled.signs)
    coupled_result = compare_orders(coupled, [0.0, 0.0], horizon, 0.2, 1.3, 32, 64)
    diagonal_result = compare_orders(diagonal, [0.0, 0.0], horizon, 0.2, 1.3, 32, 64)
    paths = [path_check(scalar, time_order=n) for n in [10, 18]]
    all_cases = grid + boundaries + [coupled_result, diagonal_result]
    checks = {
        "quadrature_refinement": max(r["quadrature_refinement_max_abs_difference"] for r in all_cases) < 2e-9,
        "score_identities": max(max(r["score_gradient_residual"], r["score_hessian_residual"]) for r in all_cases) < 2e-8,
        "analytic_hjb": max(abs(r["hjb_residual"]) for r in all_cases) < 2e-8,
        "finite_difference_hjb": max(abs(r["matched_hjb_finite_difference_residual"]) for r in derivatives) < 2e-6,
        "multiplier_derivative": max(r["lambda_derivative_error"] for r in derivatives) < 2e-6,
        "strict_boundary": max(r["boundary_residual"] for r in boundaries) < 2e-10,
        "positive_energy": min(r["energy_from_terminal_entropy"] for r in all_cases) > -2e-10,
        "zero_noise_mean_convergence": boundaries[-1]["terminal_mean_error_to_deterministic"] < 1e-3,
        "zero_noise_energy_convergence": boundaries[-1]["energy_error_to_deterministic"] < 1e-3,
        "path_energy_identity": max(r["energy_identity_error"] for r in paths) < 2e-6,
        "adjoint_martingale": max(r["adjoint_martingale_residual"] for r in paths) < 2e-6,
        "mismatch_detected": min(abs(r["mismatched_hjb_finite_difference_residual"]) for r in derivatives) > 1e-4,
        "coupling_is_material": abs(coupled_result["value"] - diagonal_result["value"]) > 1e-2,
    }
    checks = {name: bool(value) for name, value in checks.items()}
    result = {
        "schema": "hepta.pft.matched-diffusion-quadrature.v1",
        "source_parent_commit": "5a2bee2f68a8856541198d034a680ea313cf9aad",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "numpy": np.__version__, "scipy": scipy.__version__,
        "scope": "one and two gauge-coordinate binary readouts; matched diffusion covariance epsilon times Gram; floating-point quadrature checks",
        "not_claimed": ["LLM training", "new-data generalization", "interval numerical enclosure", "arbitrary diffusion covariance", "physical decentralized execution"],
        "deterministic_limit": {"terminal": target, "lambda": det_lambda, "energy": deterministic_energy},
        "multiplier_grid": grid, "expected_boundary_roots": boundaries,
        "independent_finite_difference_checks": derivatives,
        "two_cell_coupled": coupled_result, "two_cell_diagonal": diagonal_result,
        "path_energy_and_martingale": paths, "checks": checks,
        "all_passed": bool(all(checks.values())), "wall_seconds": time.perf_counter() - started,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"all_passed": result["all_passed"], "checks": checks, "wall_seconds": result["wall_seconds"]}, indent=2))
    if not result["all_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
