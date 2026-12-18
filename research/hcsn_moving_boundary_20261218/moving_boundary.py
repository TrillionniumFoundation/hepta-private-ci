"""First passage to a deterministic moving log boundary.

Each affine segment uses an exact continuous-time killed transition kernel.
Interior-state integrations use positive Gauss--Legendre quadrature. The tail
bound covers domain truncation of the exact integral, not quadrature/roundoff.
"""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy.special import erfcx, log_ndtr, ndtr

NUMERICAL_MASS_TOLERANCE = 1e-8
# Guard arithmetic outside the supported binary64 evaluation domain. These
# are rejection thresholds, never clamps or changes to the stochastic model.
MIN_DIFFUSION_SCALE = np.finfo(np.float64).tiny ** 0.25
MAX_STANDARDIZED_ARGUMENT = np.finfo(np.float64).max ** 0.25


def _log_erfcx_nonnegative(argument):
    """Stable log(erfcx) with a differentiable large-argument counterpart."""
    argument = np.asarray(argument, dtype=np.float64)
    large = argument >= 16
    safe = np.where(large, argument, 16.0)
    inverse_square = (1 / safe) ** 2
    coefficient = 1.0
    coefficients = []
    for order in range(1, 11):
        coefficient *= -(2 * order - 1) / 2
        coefficients.append(coefficient)
    correction = np.zeros_like(safe)
    for coefficient in reversed(coefficients):
        correction = (correction + coefficient) * inverse_square
    asymptotic = -0.5 * np.log(np.pi) - np.log(safe) + np.log1p(correction)
    direct = np.log(erfcx(np.where(large, 0.0, argument)))
    return np.where(large, asymptotic, direct)


def _diffusion_scale(distance, drift, sigma, duration):
    scale = sigma * np.sqrt(duration)
    with np.errstate(over="ignore", divide="ignore", invalid="ignore"):
        standardized = np.maximum(
            np.abs((distance + drift * duration) / scale),
            np.abs((distance - drift * duration) / scale),
        )
    if (
        not np.all(np.isfinite(scale))
        or np.any(sigma < MIN_DIFFUSION_SCALE)
        or np.any(sigma > MAX_STANDARDIZED_ARGUMENT)
        or np.any(scale < MIN_DIFFUSION_SCALE)
        or np.any(scale > MAX_STANDARDIZED_ARGUMENT)
        or not np.all(np.isfinite(standardized))
        or np.any(standardized > MAX_STANDARDIZED_ARGUMENT)
    ):
        raise ArithmeticError(
            "diffusion lies outside the supported binary64 arithmetic domain"
        )
    return scale


def _positive(value, name):
    value = np.asarray(value, dtype=np.float64)
    if not np.all(np.isfinite(value)) or np.any(value <= 0):
        raise ValueError(f"{name} must be finite and positive")
    return value


def hit_and_survival(distance, drift, sigma, horizon):
    """Exact first-hit probability and survival for a constant-drift diffusion.

    A stopped initial state (distance <= 0) has (hit, survival) = (1, 0).
    Survival uses a log difference, preserving small positive survival mass.
    Unsupported binary64 scales raise ArithmeticError, rather than silently
    clamping diffusion or returning a value with an invalid derivative.
    """
    sigma = _positive(sigma, "sigma")
    horizon = _positive(horizon, "horizon")
    distance, drift, sigma, horizon = np.broadcast_arrays(
        np.asarray(distance, dtype=np.float64),
        np.asarray(drift, dtype=np.float64),
        sigma,
        horizon,
    )
    if not np.all(np.isfinite(distance)) or not np.all(np.isfinite(drift)):
        raise ValueError("distance and drift must be finite")
    x = np.where(distance > 0, distance, 1.0)
    scale = _diffusion_scale(x, drift, sigma, horizon)
    z = (x + drift * horizon) / scale
    tail_argument = (x - drift * horizon) / scale
    reflected_log = np.where(
        tail_argument >= 0,
        -0.5 * z**2
        - np.log(2.0)
        + _log_erfcx_nonnegative(np.maximum(tail_argument, 0) / np.sqrt(2)),
        -2 * drift * x / sigma**2 + log_ndtr(-tail_argument),
    )
    hit = np.exp(np.logaddexp(log_ndtr(-z), reflected_log))
    normal_survival_log = log_ndtr(z)
    survival = np.exp(normal_survival_log) * (
        -np.expm1(reflected_log - normal_survival_log)
    )
    return np.where(distance > 0, hit, 1.0), np.where(distance > 0, survival, 0.0)


def discounted_hit(distance, drift, sigma, horizon, discount):
    """E[exp(-discount*tau) 1{tau <= horizon}], with no reset after hitting."""
    sigma = _positive(sigma, "sigma")
    horizon = _positive(horizon, "horizon")
    if not np.isfinite(discount) or discount < 0:
        raise ValueError("discount must be finite and nonnegative")
    if discount == 0:
        return hit_and_survival(distance, drift, sigma, horizon)[0]
    distance = np.asarray(distance, dtype=np.float64)
    if not np.all(np.isfinite(distance)) or not np.all(np.isfinite(drift)):
        raise ValueError("distance and drift must be finite")
    x = np.where(distance > 0, distance, 1.0)
    drift = np.asarray(drift, dtype=np.float64)
    root = np.hypot(drift, np.sqrt(2 * discount) * sigma)
    scale = _diffusion_scale(x, drift, sigma, horizon)
    # Keep root-|drift| before standardization; computing x-root*T first
    # erases its O(sigma) standardized contribution near deterministic contact.
    correction = 2 * discount * scale / (root + np.abs(drift))
    first_argument = (x + np.abs(drift) * horizon) / scale + correction
    tail_argument = (x - np.abs(drift) * horizon) / scale - correction
    common = -0.5 * ((x + drift * horizon) / scale) ** 2 - discount * horizon
    first = common - np.log(2.0) + _log_erfcx_nonnegative(first_argument / np.sqrt(2))
    # Rationalize root+drift when drift<0; inactive branches stay finite.
    denominator = np.where(drift < 0, root - drift, 1.0)
    decay = np.where(drift < 0, 2 * discount / denominator, (root + drift) / sigma**2)
    second = np.where(
        tail_argument >= 0,
        common
        - np.log(2.0)
        + _log_erfcx_nonnegative(np.maximum(tail_argument, 0) / np.sqrt(2)),
        -decay * x + log_ndtr(-tail_argument),
    )
    return np.where(distance > 0, np.exp(np.logaddexp(first, second)), 1.0)


def killed_kernel(source, target, drift, sigma, duration):
    """Unabsorbed endpoint density; source/target > 0, broadcasting supported.

    Brownian-bridge survival includes all between-knot crossings. There is
    no endpoint-only crossing approximation or survival renormalization.
    """
    source = _positive(source, "source")
    target = _positive(target, "target")
    sigma = _positive(sigma, "sigma")
    duration = _positive(duration, "duration")
    if not np.all(np.isfinite(drift)):
        raise ValueError("drift must be finite")
    variance = sigma**2 * duration
    normal = np.exp(-((target - source - drift * duration) ** 2) / (2 * variance))
    normal /= np.sqrt(2 * np.pi * variance)
    return normal * (-np.expm1(-2 * source * target / variance))


@lru_cache(maxsize=32)
def quadrature_grid(nodes, cutoff):
    if not isinstance(nodes, int) or not 16 <= nodes <= 4096:
        raise ValueError("nodes must be an integer in [16, 4096]")
    cutoff = float(_positive(cutoff, "cutoff"))
    points, weights = np.polynomial.legendre.leggauss(nodes)
    points, weights = (points + 1) * cutoff / 2, weights * cutoff / 2
    points.setflags(write=False)
    weights.setflags(write=False)
    return points, weights


def _validate_path(times, boundary, initial, drift, sigma):
    times = np.asarray(times, dtype=np.float64)
    boundary = np.asarray(boundary, dtype=np.float64)
    if times.ndim != 1 or len(times) < 2 or times[0] != 0:
        raise ValueError(
            "times must be one-dimensional, start at zero, and have >= 2 knots"
        )
    if boundary.shape != times.shape:
        raise ValueError("boundary must have one value per time knot")
    if not np.all(np.isfinite(times)) or not np.all(np.diff(times) > 0):
        raise ValueError("times must be finite and strictly increasing")
    if not np.all(np.isfinite(boundary)):
        raise ValueError("boundary must be finite")
    if not np.all(np.isfinite([initial, drift, sigma])) or sigma <= 0:
        raise ValueError("initial/drift must be finite and sigma must be positive")
    return times, boundary


@dataclass(frozen=True)
class PassageResult:
    hit_probability: float
    survival_probability: float
    discounted_hit: float
    unallocated_mass: float
    endpoint_tail_bound: float
    nodes: int
    cutoff: float


def _check_mass(hit, survival, discounted, missing, tail):
    values = np.asarray([hit, survival, discounted])
    if (
        not np.all(np.isfinite(values))
        or np.any(values < -1e-12)
        or np.any(values > 1 + 1e-10)
        or missing < -NUMERICAL_MASS_TOLERANCE
        or missing > tail + NUMERICAL_MASS_TOLERANCE
        or discounted > hit + NUMERICAL_MASS_TOLERANCE
    ):
        raise ArithmeticError(
            "inconsistent probability mass; refine grid or numerical regime"
        )


def first_passage(
    times, boundary, initial, drift, sigma, *, discount=0.0, nodes=256, cutoff=3.0
):
    """Risk for a fixed deterministic, continuous piecewise-linear boundary.

    A(t)=initial+drift*t+sigma*W(t), in the same log units as the boundary.
    A realized stochastic feedback path replayed here is a different model.
    Accumulating local hitting mass avoids cancellation in very small risk.
    """
    times, boundary = _validate_path(times, boundary, initial, drift, sigma)
    if not np.isfinite(discount) or discount < 0:
        raise ValueError("discount must be finite and nonnegative")
    grid, weights = quadrature_grid(nodes, cutoff)
    x0 = initial - boundary[0]
    if x0 <= 0:
        return PassageResult(1.0, 0.0, 1.0, 0.0, 0.0, nodes, float(cutoff))
    duration = np.diff(times)
    relative_drift = drift - np.diff(boundary) / duration
    hit, survival = hit_and_survival(x0, relative_drift[0], sigma, duration[0])
    discounted = discounted_hit(x0, relative_drift[0], sigma, duration[0], discount)
    if len(duration) == 1:
        _check_mass(hit, survival, discounted, 1 - hit - survival, 0.0)
        return PassageResult(
            float(hit),
            float(survival),
            float(discounted),
            float(1 - hit - survival),
            0.0,
            nodes,
            float(cutoff),
        )
    density = killed_kernel(x0, grid, relative_drift[0], sigma, duration[0])
    for step in range(1, len(duration)):
        local_hit, local_survival = hit_and_survival(
            grid, relative_drift[step], sigma, duration[step]
        )
        mass = density * weights
        hit += mass @ local_hit
        discounted += np.exp(-discount * times[step]) * (
            mass
            @ discounted_hit(
                grid, relative_drift[step], sigma, duration[step], discount
            )
        )
        if step == len(duration) - 1:
            survival = mass @ local_survival
        else:
            transition = killed_kernel(
                grid[:, None],
                grid[None, :],
                relative_drift[step],
                sigma,
                duration[step],
            )
            density = mass @ transition
    internal = times[1:-1]
    means = initial + drift * internal - boundary[1:-1]
    tail = np.sum(ndtr((means - cutoff) / (sigma * np.sqrt(internal))))
    missing = float(1 - hit - survival)
    _check_mass(hit, survival, discounted, missing, tail)
    return PassageResult(
        float(hit),
        float(survival),
        float(discounted),
        missing,
        float(min(1.0, tail)),
        nodes,
        float(cutoff),
    )


def affine_envelope(times, boundary, initial, drift, sigma):
    """Analytic risk bounds from minimum/maximum boundary segment slopes.

    The theorem also applies to random boundaries with these pathwise slope
    bounds. Endpoint evaluation here is not outward-rounded interval arithmetic.
    """
    times, boundary = _validate_path(times, boundary, initial, drift, sigma)
    slopes = np.diff(boundary) / np.diff(times)
    x = initial - boundary[0]
    lower, _ = hit_and_survival(x, drift - min(slopes), sigma, times[-1])
    upper, _ = hit_and_survival(x, drift - max(slopes), sigma, times[-1])
    return float(lower), float(upper)


def curvature_envelopes(times, boundary, curvature_bound):
    """Continuous lower/upper polygons enclosing a C2 interpolated boundary.

    Supply an independently justified |b''| bound per interval. A global
    offset preserves continuity at knots. Keep the absolute initial state
    unchanged when evaluating these paths: its initial distance must change.
    """
    times = np.asarray(times, dtype=np.float64)
    boundary = np.asarray(boundary, dtype=np.float64)
    _validate_path(times, boundary, 0.0, 0.0, 1.0)
    curvature = np.broadcast_to(
        np.asarray(curvature_bound, dtype=np.float64), np.diff(times).shape
    )
    if not np.all(np.isfinite(curvature)) or np.any(curvature < 0):
        raise ValueError("curvature bounds must be finite and nonnegative")
    error = float(np.max(curvature * np.diff(times) ** 2 / 8))
    return boundary - error, boundary + error, error
