"""Initial-gap coordinates for the frozen instantaneous-reset law.

NumPy/F64 reference, not HIA/GPU code. Observations are (count, terminal_gap).
Parameters are (initial_gap, drift, sigma, barrier, time). Never reconstruct
the initial gap through barrier - rounded_voltage. Sampling uses exact rational
threshold comparisons on the *already computed F64* endpoint increment and
variance. This is not an exact-real guarantee for all preceding arithmetic.
"""

from fractions import Fraction
import math

import numpy as np


PARAMETERS = ("initial_gap", "drift", "sigma", "barrier", "time")
MAX_COUNT = 2**52


def _geometry(initial_gap, mu, sigma, barrier, time):
    arrays = np.broadcast_arrays(*[
        np.asarray(x, dtype=np.float64)
        for x in (initial_gap, mu, sigma, barrier, time)
    ])
    g, mu, sigma, b, t = arrays
    if not all(np.all(np.isfinite(x)) for x in arrays):
        raise ValueError("finite physical parameters required")
    if np.any((g <= 0) | (sigma <= 0) | (b <= 0) | (t <= 0)):
        raise ValueError("initial_gap, sigma, barrier and time must be positive")
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        q = sigma * sigma * t
    if not np.all(np.isfinite(q)) or np.any(q <= 0):
        raise ArithmeticError("variance outside F64 range")
    return g, mu, sigma, b, t, q


def initial_gap_log_density_score(count, gap, initial_gap, mu, sigma, barrier, time):
    """Broadcast log p(N,U) and its five-coordinate fixed-(N,U) score.

    The n=0 barrier score at fixed initial gap is identically zero. It is
    evaluated directly, not by cancelling two large voltage-coordinate scores.
    The measure-zero derivative kink n>0 and U=barrier is rejected. This
    reference rejects nonrepresentable intermediates; it gives no uniform
    floating-point error bound or second-order autograd contract.
    """
    raw_count = np.asarray(count)
    if (raw_count.dtype.kind not in "iu" or np.any(raw_count < 0)
            or np.any(raw_count > MAX_COUNT)):
        raise ValueError("nonnegative integer counts <=2**52 required")
    geometry = _geometry(initial_gap, mu, sigma, barrier, time)
    n, u, g, mu, sigma, b, t, q = np.broadcast_arrays(
        raw_count.astype(np.float64), np.asarray(gap, dtype=np.float64), *geometry
    )
    if not np.all(np.isfinite(u)) or np.any(u <= 0):
        raise ValueError("finite positive terminal gaps required")
    if np.any((n > 0) & (u == b)):
        raise ValueError("barrier derivative undefined at n>0, gap=barrier")
    negative = (n > 0) & (u > b)
    with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
        d = n * b + g
        z = d - u - mu * t
        zv, z2v = z / q, (z / np.sqrt(q)) ** 2
        # Inactive branch operands are masked before correction products.
        d0 = np.where(negative, (n - 1) * b + g, 0.0)
        w = np.where(negative, u - b, 0.0)
        c = 2 * d0 * w / q
        selected = np.where(negative, u + d0, d)
        k = np.where(negative, 2 * b * selected / q, 2 * d * u / q)
        if (not all(np.all(np.isfinite(x)) for x in (d, z, c, selected, k))
                or np.any(k <= 0) or np.any(selected <= 0)):
            raise ArithmeticError("image geometry outside F64 range")
        normal = -0.5 * (math.log(2 * math.pi) + np.log(q) + z2v)
        denominator = -np.expm1(-k)
        log_density = normal - c + np.log(denominator)
        image_factor = k * np.exp(-k) / denominator
        zero = np.zeros_like(z)
        gaussian = np.stack((
            -zv, z / (sigma * sigma), (z2v - 1) / sigma,
            -n * zv, mu * zv + 0.5 * (z2v - 1) / t,
        ), axis=-1)
        dc = np.stack((
            2 * w / q, zero, -2 * c / sigma,
            2 * ((n - 1) * w - d0) / q, -c / t,
        ), axis=-1)
        dlogk = np.stack((
            1 / selected, zero, -2 / sigma,
            np.where(negative, 1 / b + (n - 1) / selected, n / d), -1 / t,
        ), axis=-1)
        score = gaussian - dc + image_factor[..., None] * dlogk
    if not all(np.all(np.isfinite(x)) for x in (log_density, score)):
        raise ArithmeticError("density or score outside F64 range")
    return {
        "log_density": log_density,
        "score": score,
        "negative_voltage_branch": negative,
    }


def _count_and_gap(delta, variance, exponential, initial_gap, barrier):
    """Exact decisions and one final gap rounding for represented F64 inputs."""
    delta, q, e, g, b = (
        Fraction.from_float(float(x))
        for x in (delta, variance, exponential, initial_gap, barrier)
    )
    qe = q * e

    def crossed(n):
        if n == 0:
            return True
        h = g + (n - 1) * b
        # D=(delta+sqrt(delta**2+2*q*e))/2 >= h iff this holds.
        return delta >= h or qe >= 2 * h * (h - delta)

    if not crossed(1):
        count = 0
    else:
        if crossed(MAX_COUNT + 1):
            raise ArithmeticError("sampled count exceeds exact F64 integer cap")
        low, high = 1, MAX_COUNT + 1
        while high - low > 1:
            middle = (low + high) // 2
            if crossed(middle):
                low = middle
            else:
                high = middle
        count = low
    exact_gap = count * b + g - delta
    if exact_gap <= 0:
        raise ArithmeticError("internal exact bridge/count invariant failed")
    try:
        gap = float(exact_gap)
    except OverflowError as error:
        raise ArithmeticError("sampled terminal gap outside F64 range") from error
    if not math.isfinite(gap) or gap <= 0:
        raise ArithmeticError("sampled terminal gap outside F64 range")
    return count, gap


def sample_from_base(normal, bridge_exponential, initial_gap, mu, sigma, barrier, time):
    """Supply independent standard-normal and Exp(1) draws for the joint law.

    No RNG is called. Counts are determined by exact rational threshold tests,
    including equality, for the computed F64 delta=mu*t+sqrt(q)*normal and q.
    Terminal U=N*b+g-delta is rounded once from its exact rational sum. Normal
    generation and the computation of delta/q retain their own numerical error.

    This intentionally slow reference uses at most 54 count decisions per
    element, no rounded bridge maximum, and no differentiation through floor.
    Return voltage=b-U only for payoffs/diagnostics, retaining its path derivative;
    it must not replace U as the stored state for the next shared-barrier step.
    """
    geometry = _geometry(initial_gap, mu, sigma, barrier, time)
    z, e, g, mu, sigma, b, t, q = np.broadcast_arrays(
        np.asarray(normal, dtype=np.float64),
        np.asarray(bridge_exponential, dtype=np.float64), *geometry
    )
    if (not np.all(np.isfinite(z)) or not np.all(np.isfinite(e))
            or np.any(e <= 0)):
        raise ValueError("finite normal and strictly positive exponential required")
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        delta = mu * t + np.sqrt(q) * z
    if not np.all(np.isfinite(delta)):
        raise ArithmeticError("endpoint increment outside F64 range")
    count = np.empty(z.shape, dtype=np.int64)
    gap = np.empty(z.shape, dtype=np.float64)
    for index in np.ndindex(z.shape):
        count[index], gap[index] = _count_and_gap(
            delta[index], q[index], e[index], g[index], b[index]
        )
    voltage = b - gap
    if not np.all(np.isfinite(voltage)):
        raise ArithmeticError("derived payoff voltage outside F64 range")
    return {
        "count": count,
        "gap": gap,
        "voltage": voltage,
        "endpoint_increment": delta,
        "variance": q,
    }
