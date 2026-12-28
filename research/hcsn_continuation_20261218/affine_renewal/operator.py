"""Closed finite sums, including a continuous refractory-time derivative."""

import math
import sys
from pathlib import Path

import numpy as np
from scipy.special import log_ndtr

REFERENCE = Path(__file__).resolve().parents[2] / "hcsn_moving_boundary_20261218"
if str(REFERENCE) not in sys.path:
    sys.path.insert(0, str(REFERENCE))
from moving_boundary import hit_and_survival, _log_erfcx_nonnegative
from renewal_transport import affine_hit_density

NAMES = ("initial_margin", "reset_margin", "drift", "sigma", "refractory", "horizon")


def _first(x, a, sigma, t):
    scale = sigma * np.sqrt(t)
    z, v = (x + a * t) / scale, (x - a * t) / scale
    reflected_log = np.where(
        v >= 0, -0.5 * z ** 2 - np.log(2.0)
        + _log_erfcx_nonnegative(np.maximum(v, 0) / np.sqrt(2)),
        -2 * a * x / sigma ** 2 + log_ndtr(-v))
    reflected = np.exp(reflected_log)
    density_normal = np.exp(-0.5 * z ** 2) / np.sqrt(2 * np.pi)
    cdf = hit_and_survival(x, a, sigma, t)[0]
    rate = affine_hit_density(x, a, sigma, t)
    fx = -2 * density_normal / scale - 2 * a * reflected / sigma ** 2
    fa = -2 * x * reflected / sigma ** 2
    fs = 2 * x * density_normal / (sigma * scale) + 4 * a * x * reflected / sigma ** 3
    derivatives = np.zeros((len(x), 4))
    live = rate > 0
    xl, tl, fl = x[live], t[live], rate[live]
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        derivatives[live, 0] = fl * (1 / xl - (xl + a * tl) / (sigma ** 2 * tl))
        derivatives[live, 1] = -fl * (xl + a * tl) / sigma ** 2
        derivatives[live, 2] = fl * (-1 / sigma + (xl + a * tl) ** 2 / (sigma ** 3 * tl))
        derivatives[live, 3] = fl * (-1.5 / tl + (xl ** 2 / tl ** 2 - a ** 2) / (2 * sigma ** 2))
    return cdf, rate, np.column_stack((fx, fa, fs)), derivatives


def evaluate(initial_margin, reset_margin, drift, sigma, refractory, horizon, max_terms=4096):
    """Exact real-model count/rate/moments; floating evaluation uses stable CDFs.

Coefficients and the affine boundary slope are constant over the horizon.
After every hit, wait refractory time and restart at reset_margin. The drift
argument is measured relative to that affine boundary. Fixed positive sigma
and margins are essential to smoothness at event-count support transitions.
"""
    values = (initial_margin, reset_margin, drift, sigma, refractory, horizon)
    if any(np.ndim(v) != 0 or getattr(v, "requires_grad", False) for v in values):
        raise ValueError("ordinary real scalar parameters required")
    x0, xr, a, sigma, r, horizon = map(float, values)
    if (not all(math.isfinite(v) for v in (x0, xr, a, sigma, r, horizon))
            or min(x0, xr, sigma, r) <= 0 or horizon < 0
            or type(max_terms) is not int or max_terms < 1):
        raise ValueError("finite parameters, positive margins/diffusion/delay and nonnegative horizon required")
    ratio = horizon / r
    if not math.isfinite(ratio) or ratio > max_terms:
        raise MemoryError("analytic renewal sum exceeds the explicit term budget")
    k = np.arange(math.floor(ratio) + 1, dtype=float)
    duration = horizon - k * r
    k, duration = k[duration > 0], duration[duration > 0]
    distance = x0 + k * xr
    if len(k):
        tail, flux, fc, fd = _first(distance, a, sigma, duration)
        tail_gradient = np.column_stack((fc[:, 0], k * fc[:, 0], fc[:, 1],
                                         fc[:, 2], -k * flux, flux))
        rate_gradient = np.column_stack((fd[:, 0], k * fd[:, 0], fd[:, 1],
                                         fd[:, 2], -k * fd[:, 3], fd[:, 3]))
    else:
        tail = flux = np.empty(0)
        tail_gradient = rate_gradient = np.empty((0, 6))
    mean, rate = float(tail.sum()), float(flux.sum())
    second = float((2 * k + 1) @ tail)
    gradient_mean, gradient_rate = tail_gradient.sum(0), rate_gradient.sum(0)
    gradient_second = (2 * k + 1) @ tail_gradient
    variance = second - mean * mean
    gradient_variance = gradient_second - 2 * mean * gradient_mean
    probabilities = np.diff(np.concatenate(([1.0], tail, [0.0]))) * -1
    arrays = (tail, flux, tail_gradient, rate_gradient, gradient_variance, probabilities)
    if (not all(np.isfinite(v).all() for v in arrays)
            or not all(math.isfinite(v) for v in (mean, rate, second, variance))
            or min(probabilities) < -1e-12 or variance < -1e-12):
        raise ArithmeticError("closed renewal evaluation left its finite probability domain")
    return {"mean_count": mean, "intensity": rate, "second_moment": second, "variance": variance,
            "probabilities": probabilities, "tail_probabilities": tail,
            "event_indices": k.astype(int) + 1, "effective_distances": distance,
            "effective_durations": duration,
            "gradients": {"mean_count": dict(zip(NAMES, map(float, gradient_mean))),
                          "intensity": dict(zip(NAMES, map(float, gradient_rate))),
                          "variance": dict(zip(NAMES, map(float, gradient_variance)))},
            "scope": "homogeneous drift/diffusion, fixed positive reset margin and continuous refractory time"}
