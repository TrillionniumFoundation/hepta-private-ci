"""First passage with a correlated Gaussian boundary and a fixed polygon trend.

This is the standard relative-diffusion reduction, exposed as a scalar adapter.
It does not solve a nonlinear endogenous stochastic free-boundary problem.
"""

import math

import numpy as np

from moving_boundary import PassageResult, first_passage


def effective_diffusion(sigma_state, sigma_boundary, correlation):
    """Standard deviation of the state-minus-boundary Brownian increment.

    The cancellation-safe form equals sqrt(sa**2 + sb**2 - 2*rho*sa*sb).
    Exact common noise can cancel completely; unrepresentable nonzero noise
    is rejected instead of being silently classified as deterministic.
    """
    values = (sigma_state, sigma_boundary, correlation)
    if not all(np.ndim(value) == 0 and np.isfinite(value) for value in values):
        raise ValueError("diffusions and correlation must be finite scalars")
    sa, sb, rho = map(float, values)
    if sa < 0 or sb < 0 or not -1 <= rho <= 1:
        raise ValueError("diffusions must be nonnegative and correlation in [-1, 1]")
    independent = math.sqrt(2 * (1 - rho)) * math.sqrt(sa) * math.sqrt(sb)
    sigma = math.hypot(sa - sb, independent)
    exact_zero = sa == sb and (sa == 0 or rho == 1)
    if not math.isfinite(sigma) or (sigma == 0 and not exact_zero):
        raise ArithmeticError("relative diffusion is not representable in binary64")
    return sigma


def joint_first_passage(
    times,
    boundary_trend,
    state_initial,
    boundary_base,
    drift_state,
    drift_boundary,
    sigma_state,
    sigma_boundary,
    correlation,
    *,
    discount=0.0,
    nodes=256,
    cutoff=3.0,
):
    """Return first-hit risk for A(t) <= B(t), including initial contact.

    A = state_initial + drift_state*t + sigma_state*W.
    B = boundary_base + boundary_trend(t) + drift_boundary*t
        + sigma_boundary*(correlation*W + sqrt(1-correlation**2)*Z).

    W and Z are independent standard Brownian motions. The supplied trend
    is deterministic and linear between the supplied time knots. Its initial
    value need not be zero, so B(0) = boundary_base + boundary_trend[0].
    Zero relative diffusion is solved by exact piecewise-linear intersection;
    nodes/cutoff are then only retained as requested configuration metadata.
    """
    sigma = effective_diffusion(sigma_state, sigma_boundary, correlation)
    values = (state_initial, boundary_base, drift_state, drift_boundary, discount)
    if not all(np.ndim(value) == 0 and np.isfinite(value) for value in values):
        raise ValueError("initial values, drifts and discount must be finite scalars")
    if discount < 0:
        raise ValueError("discount must be nonnegative")
    initial = float(state_initial) - float(boundary_base)
    drift = float(drift_state) - float(drift_boundary)
    if not math.isfinite(initial) or not math.isfinite(drift):
        raise ArithmeticError("relative initial value or drift overflows binary64")
    if sigma > 0:
        return first_passage(
            times,
            boundary_trend,
            initial,
            drift,
            sigma,
            discount=discount,
            nodes=nodes,
            cutoff=cutoff,
        )
    times = np.asarray(times, dtype=np.float64)
    trend = np.asarray(boundary_trend, dtype=np.float64)
    if (
        times.ndim != 1
        or len(times) < 2
        or times[0] != 0
        or not np.all(np.isfinite(times))
        or not np.all(np.diff(times) > 0)
        or trend.shape != times.shape
        or not np.all(np.isfinite(trend))
    ):
        raise ValueError(
            "finite matching paths with increasing times from zero are required"
        )
    if not isinstance(nodes, int) or not 16 <= nodes <= 4096:
        raise ValueError("nodes must be an integer in [16, 4096]")
    if np.ndim(cutoff) != 0 or not np.isfinite(cutoff) or cutoff <= 0:
        raise ValueError("cutoff must be finite and positive")
    with np.errstate(over="ignore", invalid="ignore"):
        distance = initial + drift * times - trend
    if not np.all(np.isfinite(distance)):
        raise ArithmeticError("deterministic relative path overflows binary64")
    contacts = np.flatnonzero(distance <= 0)
    if len(contacts) == 0:
        return PassageResult(0.0, 1.0, 0.0, 0.0, 0.0, nodes, float(cutoff))
    index = int(contacts[0])
    hit_time = 0.0
    if index > 0:
        left, right = distance[index - 1 : index + 1]
        scale = max(left, -right)
        fraction = (left / scale) / (left / scale - right / scale)
        hit_time = float(
            times[index - 1] + fraction * (times[index] - times[index - 1])
        )
    discounted = math.exp(-float(discount) * hit_time)
    return PassageResult(1.0, 0.0, discounted, 0.0, 0.0, nodes, float(cutoff))
