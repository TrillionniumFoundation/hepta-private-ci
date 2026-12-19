"""Bounded analytic Newton solves for a fixed proper-loss linear head."""

from fractions import Fraction
import math
import sys
import numpy as np
from proper_loss import proper_loss

GRADIENT_TOLERANCE = 2e-12
MAX_UPDATES = 40
MAX_BACKTRACKS = 40
ARMIJO = 0.25


def norm(vector):
    return math.sqrt(math.fsum(float(x) * float(x) for x in vector))


def evaluate(rows, coefficients, ridge):
    rows = tuple(rows)
    theta = np.asarray(coefficients, dtype=np.float64)
    if not rows or len(rows) > 128 or theta.ndim != 1 or not 1 <= theta.size <= 8:
        raise ValueError("Registered finite rows and coefficient dimension required")
    if not np.isfinite(theta).all() or not math.isfinite(ridge) or not 0 < ridge <= 1:
        raise ValueError("Finite coefficients and positive ridge required")
    if any(type(row.weight) is not Fraction or row.weight < 0 for row in rows):
        raise ValueError("Nonnegative exact quadrature weights required")
    if sum((row.weight for row in rows), Fraction(0)) != 1:
        raise ValueError("Complete exact quadrature mass required")
    terms = []
    for row in rows:
        if len(row.phi) != theta.size or any(
            not math.isfinite(x) or abs(x) > 1 for x in row.phi
        ):
            raise ValueError("Finite bounded fixed features required")
        prediction = math.fsum(float(c) * x for c, x in zip(theta, row.phi))
        loss, gradient, curvature = proper_loss(row.eta, prediction, row.outcome)
        terms.append((float(row.weight), row.phi, loss, gradient, curvature))
    value = math.fsum(weight * loss for weight, _, loss, _, _ in terms)
    value += 0.5 * ridge * math.fsum(float(c) * float(c) for c in theta)
    gradient = np.array(
        [
            math.fsum(w * g * phi[j] for w, phi, _, g, _ in terms) + ridge * theta[j]
            for j in range(theta.size)
        ],
        dtype=np.float64,
    )
    hessian = np.zeros((theta.size, theta.size), dtype=np.float64)
    for j in range(theta.size):
        for k in range(j, theta.size):
            entry = math.fsum(w * c * phi[j] * phi[k] for w, phi, _, _, c in terms)
            if j == k:
                entry += ridge
            hessian[j, k] = hessian[k, j] = entry
    if not (
        math.isfinite(value)
        and np.isfinite(gradient).all()
        and np.isfinite(hessian).all()
    ):
        raise ValueError("Nonfinite objective or derivative")
    return value, gradient, hessian


def solve(rows, ridge, record):
    rows = tuple(rows)
    if not rows:
        raise ValueError("Nonempty fixed dataset required")
    dimension = len(rows[0].phi)
    theta = np.zeros(dimension, dtype=np.float64)
    evaluate(rows, theta, ridge)  # Full input admission before either solver.
    if all(row.eta == 0 for row in rows):
        design = np.array(
            [[math.sqrt(float(row.weight)) * x for x in row.phi] for row in rows],
            dtype=np.float64,
        )
        targets = np.array([math.sqrt(float(row.weight)) * row.outcome for row in rows])
        augmented = np.vstack((design, math.sqrt(ridge) * np.eye(dimension)))
        rhs = np.concatenate((targets, np.zeros(dimension)))
        theta, residuals, rank, singular = np.linalg.lstsq(augmented, rhs, rcond=None)
        value, gradient, hessian = evaluate(rows, theta, ridge)
        record(
            {
                "type": "neutral_lstsq",
                "coefficients": theta.tolist(),
                "objective": value,
                "gradient_norm": norm(gradient),
                "rank": int(rank),
                "singular_values": singular.tolist(),
                "least_squares_calls": 1,
            }
        )
        if rank != dimension or norm(gradient) > GRADIENT_TOLERANCE:
            raise RuntimeError("The one allowed neutral solve failed its residual gate")
        return theta, {
            "solver": "one_augmented_lstsq",
            "linear_solves": 1,
            "updates": 0,
            "gradient_norm": norm(gradient),
            "objective": value,
        }
    solves = 0
    for iteration in range(MAX_UPDATES + 1):
        value, gradient, hessian = evaluate(rows, theta, ridge)
        gradient_norm = norm(gradient)
        record(
            {
                "type": "iterate",
                "iteration": iteration,
                "coefficients": theta.tolist(),
                "objective": value,
                "gradient": gradient.tolist(),
                "gradient_norm": gradient_norm,
            }
        )
        if gradient_norm <= GRADIENT_TOLERANCE:
            return theta, {
                "solver": "damped_analytic_newton",
                "linear_solves": solves,
                "updates": iteration,
                "gradient_norm": gradient_norm,
                "objective": value,
            }
        if iteration == MAX_UPDATES:
            raise RuntimeError("Maximum fixed Newton updates reached")
        direction = np.linalg.solve(hessian, -gradient)
        solves += 1
        directional = math.fsum(
            float(g) * float(p) for g, p in zip(gradient, direction)
        )
        if (
            not np.isfinite(direction).all()
            or not math.isfinite(directional)
            or directional >= 0
        ):
            raise RuntimeError(
                "Newton direction is not a finite strict descent direction"
            )
        record(
            {
                "type": "direction",
                "iteration": iteration,
                "direction": direction.tolist(),
                "directional_derivative": directional,
                "linear_system_residual": norm(hessian @ direction + gradient),
            }
        )
        accepted = False
        for backtrack in range(MAX_BACKTRACKS + 1):
            step = 2.0**-backtrack
            candidate = theta + step * direction
            try:
                candidate_value, _, _ = evaluate(rows, candidate, ridge)
            except ValueError as exc:
                record(
                    {
                        "type": "trial",
                        "iteration": iteration,
                        "backtrack": backtrack,
                        "step": step,
                        "accepted": False,
                        "domain_error": str(exc),
                    }
                )
                continue
            allowance = (
                64 * sys.float_info.epsilon * (1 + abs(value) + abs(candidate_value))
            )
            ceiling = value + ARMIJO * step * directional + allowance
            accepted = candidate_value <= ceiling
            record(
                {
                    "type": "trial",
                    "iteration": iteration,
                    "backtrack": backtrack,
                    "step": step,
                    "accepted": bool(accepted),
                    "objective": candidate_value,
                    "armijo_ceiling": ceiling,
                    "numerical_allowance": allowance,
                    "directional_derivative": directional,
                }
            )
            if accepted:
                theta = candidate
                break
        if not accepted:
            raise RuntimeError("No accepted step in the fixed backtracking range")
    raise RuntimeError("Unreachable solver exit")
