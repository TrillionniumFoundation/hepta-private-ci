"""Fixed-feature global-NDU quadratic readout; NumPy, no autograd.

Bounds here are floating-point primal/dual diagnostics, not outward intervals
or guarantees about decoded semantic quality.
"""
from dataclasses import dataclass
import math
import time
import numpy as np


@dataclass
class Block:
    mode: int
    target: np.ndarray
    weights: np.ndarray
    scale: float


def simplex(value, floor=0.0):
    """Euclidean projection with a declared positive entropy-domain floor."""
    flat = np.asarray(value, dtype=np.float64).ravel()
    mass = 1.0 - len(flat) * floor
    if not 0 < mass <= 1 or not np.isfinite(flat).all():
        raise ValueError("finite projection and admissible floor required")
    ordered = np.sort(flat - floor)[::-1]
    cumulative = np.cumsum(ordered) - mass
    support = np.flatnonzero(ordered > cumulative / np.arange(1, len(flat) + 1))
    threshold = cumulative[support[-1]] / (support[-1] + 1)
    result = np.maximum(flat - floor - threshold, 0.0) + floor
    result[np.argmax(result)] += 1.0 - result.sum()
    return result.reshape(np.shape(value))


class QuadraticReadout:
    """n-by-n weighted ridge systems, including regularization of the bias.

ell_im sums weights_ib * squared output error / scale_b over blocks in m.
The regularizer is lambda * sum_blocks ||W_b||_F^2 / scale_b.
Input skip values have already been subtracted from training targets.
"""
    def __init__(self, features, blocks, regularization=0.1, rho=1.0):
        self.x = np.asarray(features, dtype=np.float64)
        self.n = len(self.x)
        self.blocks = blocks
        self.regularization = float(regularization)
        self.rho = float(rho)
        if self.n < 1 or self.x.ndim != 2 or not np.isfinite(self.x).all():
            raise ValueError("finite feature matrix required")
        if not self.regularization > 0 or not self.rho > 0:
            raise ValueError("positive ridge and risk parameters required")
        for block in blocks:
            if (block.mode not in range(4) or block.target.ndim != 2
                    or len(block.target) != self.n or block.weights.shape != (self.n,)
                    or not np.isfinite(block.target).all()
                    or not np.isfinite(block.weights).all()
                    or np.min(block.weights) < 0 or not block.scale > 0):
                raise ValueError("invalid quadratic block")
        self.kernel = self.x @ self.x.T
        self.modes = np.array([b.mode for b in blocks])
        self.weights = np.stack([b.weights for b in blocks])
        self.grams = np.stack([b.target @ b.target.T / b.scale for b in blocks])
        self.identity = np.eye(self.n)
        self.solve_calls = 0

    def evaluate(self, theta):
        theta = np.asarray(theta, dtype=np.float64)
        if (theta.shape != (self.n, 4) or not np.isfinite(theta).all()
                or theta.min() < 0 or abs(theta.sum() - 1) > 1e-10):
            raise ValueError("feasible joint task/modality distribution required")
        alpha = theta.sum(axis=1)
        if alpha.min() <= 0:
            raise ValueError("positive task mass required for entropy gradient")
        c = alpha[:, None] / 8 + theta / 2
        weighted = c[:, self.modes].T * self.weights
        root = np.sqrt(weighted)
        systems = (root[:, :, None] * self.kernel * root[:, None, :]
                   + self.regularization * self.identity)
        rhs = root[:, :, None] * self.identity
        b = root[:, :, None] * np.linalg.solve(systems, rhs)
        self.solve_calls += len(self.blocks)
        h = self.kernel @ b
        residual = h - self.identity
        error_grams = residual @ self.grams @ residual.transpose(0, 2, 1)
        diagonal = np.diagonal(error_grams, axis1=1, axis2=2)
        losses = np.zeros((self.n, 4))
        for mode in range(4):
            selected = self.modes == mode
            losses[:, mode] = (diagonal[selected] * self.weights[selected]).sum(axis=0)
        penalty = self.regularization * np.einsum(
            "bii->", b.transpose(0, 2, 1) @ self.kernel @ b @ self.grams)
        coupled = losses.sum(axis=1) / 8 + losses.max(axis=1) / 2
        peak = float(np.max(self.rho * coupled))
        risk = (peak + math.log(float(np.exp(self.rho * coupled - peak).mean()))) / self.rho
        entropy = float(np.sum(alpha * np.log(self.n * alpha))) / self.rho
        primal = float(risk + penalty)
        dual_at_computed_inner = float(np.sum(c * losses) + penalty - entropy)
        # A W - X^T D Y = X^T R Y. Since A >= lambda I, the
        # inner quadratic suboptimality is <= ||X^T R Y||_F^2/lambda.
        r = weighted[:, :, None] * h + self.regularization * b
        r -= weighted[:, :, None] * self.identity
        residual_norms = np.einsum(
            "bii->", r.transpose(0, 2, 1) @ self.kernel @ r @ self.grams)
        correction = max(0.0, float(residual_norms / self.regularization))
        dual = dual_at_computed_inner - correction
        if primal - dual < -1e-9:
            raise ValueError("negative primal-dual gap beyond numerical tolerance")
        gradient = (losses.sum(axis=1)[:, None] / 8 + losses / 2
                    - (np.log(self.n * alpha)[:, None] + 1) / self.rho)
        if not all(np.isfinite(v).all() for v in (b, losses, gradient)):
            raise ValueError("non-finite readout solve")
        return {"theta": theta.copy(), "alpha": alpha, "c": c, "b": b,
                "losses": losses, "penalty": float(penalty), "primal": primal,
                "dual": dual, "gap": primal-dual, "gradient": gradient,
                "inner_residual_correction": correction}

    def fit(self, objective, tolerance=1e-7, max_iterations=2048):
        if objective not in ("mse", "ndu"):
            raise ValueError("unknown training objective")
        started = time.perf_counter()
        current = self.evaluate(np.full((self.n, 4), 1 / (self.n * 4)))
        trace, step, iterations = [], 1.0, 0
        stop = "mse_closed_form"
        if objective == "ndu":
            stop = "iteration_limit"
            for iterations in range(max_iterations + 1):
                if iterations % 25 == 0 or current["gap"] <= tolerance:
                    trace.append({k: current[k] for k in ("primal", "dual", "gap")})
                    trace[-1]["iteration"] = iterations
                if current["gap"] <= tolerance:
                    stop = "primal_dual_tolerance"
                    break
                if iterations == max_iterations:
                    break
                old = current
                for _ in range(50):
                    proposal = simplex(old["theta"] + step * old["gradient"],
                                       floor=1e-12 / (self.n * 4))
                    displacement = proposal - old["theta"]
                    candidate = self.evaluate(proposal)
                    ascent = float(np.sum(old["gradient"] * displacement))
                    if candidate["dual"] >= old["dual"] + 1e-4 * ascent - 1e-14:
                        current = candidate
                        break
                    step *= 0.5
                else:
                    stop = "line_search_limit"
                    break
                change = current["gradient"] - old["gradient"]
                denominator = -float(np.sum(displacement * change))
                if denominator > 1e-20:
                    step = float(np.clip(np.sum(displacement**2) / denominator, 1e-6, 100))
                else:
                    step = min(2 * step, 100)
        current["metadata"] = {
            "objective": objective, "stop": stop, "iterations": iterations,
            "elapsed_seconds": time.perf_counter()-started,
            "small_matrix_solves": self.solve_calls, "trace": trace,
            "tolerance": tolerance, "max_iterations": max_iterations,
            "theta_component_floor": 1e-12 / (self.n * 4),
            "outward_numerical_interval": False,
            "floating_primal_dual_gap": current["gap"],
            "gap_objective": "global_ndu_quadratic_surrogate_even_for_mse_arm",
            "mse_regularized_objective_at_returned_readout": float(
                current["losses"].mean() + current["penalty"]),
            "inner_residual_correction": current["inner_residual_correction"],
            "semantic_or_decoded_optimum_claimed": False,
        }
        return current

    def predict_blocks(self, fitted, features):
        cross = np.asarray(features, dtype=np.float64) @ self.x.T
        return [cross @ (b @ block.target)
                for b, block in zip(fitted["b"], self.blocks)]
