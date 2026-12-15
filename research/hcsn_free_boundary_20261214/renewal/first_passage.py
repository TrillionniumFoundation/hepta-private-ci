"""Constant-coefficient Brownian first passage and deterministic-delay renewal.

This is a continuous-law reference, not the R12 Erlang model or a feedback
boundary solver. Gradients refer to the stated real-valued analytic functions;
binary64 value probabilities may underflow while their log gradients survive.
"""

from dataclasses import dataclass
import math

import numpy as np
from scipy.special import log_ndtr


@dataclass(frozen=True)
class FirstPassageResult:
    probability: np.ndarray
    log_probability: np.ndarray
    jacobian: np.ndarray
    log_jacobian: np.ndarray


@dataclass(frozen=True)
class RenewalResult:
    expected_count: float
    second_moment: float
    intensity: float
    jacobian: np.ndarray
    arrival_probabilities: np.ndarray


def _real(value):
    raw = np.asarray(value)
    if np.iscomplexobj(raw):
        raise ValueError("real inputs required")
    return np.asarray(raw, dtype=np.float64)


def _inputs(x, mu, sigma, t):
    values = np.broadcast_arrays(*[_real(v) for v in (x, mu, sigma, t)])
    if any(not np.isfinite(v).all() for v in values):
        raise ValueError("all inputs must be finite")
    if any(np.any(values[i] <= 0) for i in (0, 2, 3)):
        raise ValueError("distance, sigma and time must be strictly positive")
    return values


def _resolved(*values):
    if any(not np.isfinite(v).all() for v in values):
        raise FloatingPointError("analytic reference unresolved in binary64")


def first_passage(x, mu, sigma, t):
    """P(inf{s: x + mu*s + sigma*W_s <= 0} <= t), with broadcasting.

    The last Jacobian axis is [x, mu, sigma, t]. ``log_jacobian`` is the
    derivative of log(probability), not the logarithm of a signed derivative.
    Inputs must be finite with x, sigma, t > 0. No probability clipping is used.
    Unrepresentable intermediate values raise FloatingPointError.
    """
    x, mu, sigma, t = _inputs(x, mu, sigma, t)
    with np.errstate(over="raise", divide="raise", invalid="raise", under="ignore"):
        scale = sigma * np.sqrt(t)
        d1, d2 = (-x - mu * t) / scale, (-x + mu * t) / scale
        sigma2 = sigma * sigma
        log_r = -2 * mu * x / sigma2 + log_ndtr(d2)
        log_f = np.logaddexp(log_ndtr(d1), log_r)
        log_c = -0.5 * d1 * d1 - 0.5 * math.log(2 * math.pi)
        c, r = np.exp(log_c), np.exp(log_r)
        c_ratio, r_ratio = np.exp(log_c - log_f), np.exp(log_r - log_f)
        jac = np.stack((-2 * c / scale - 2 * mu * r / sigma2,
                        -2 * x * r / sigma2,
                        2 * x * c / (sigma * scale) + 4 * mu * x * r / (sigma2 * sigma),
                        x * c / (scale * t)), axis=-1)
        log_jac = np.stack((-2 * c_ratio / scale - 2 * mu * r_ratio / sigma2,
                            -2 * x * r_ratio / sigma2,
                            2 * x * c_ratio / (sigma * scale)
                            + 4 * mu * x * r_ratio / (sigma2 * sigma),
                            x * c_ratio / (scale * t)), axis=-1)
        probability = np.exp(log_f)
    _resolved(probability, log_f, jac, log_jac)
    return FirstPassageResult(probability, log_f, jac, log_jac)


def discounted_first_passage(x, mu, sigma, t, q):
    """Return (E[exp(-q*tau) 1{tau<=t}], its log), for finite q >= 0."""
    x, mu, sigma, t = _inputs(x, mu, sigma, t)
    x, mu, sigma, t, q = np.broadcast_arrays(x, mu, sigma, t, _real(q))
    if not np.isfinite(q).all() or np.any(q < 0):
        raise ValueError("discount rate must be finite and nonnegative")
    with np.errstate(over="raise", divide="raise", invalid="raise", under="ignore"):
        scale, sigma2 = sigma * np.sqrt(t), sigma * sigma
        nu = np.hypot(mu, math.sqrt(2) * np.sqrt(q) * sigma)
        left = (nu - mu) * x / sigma2 + log_ndtr((-x - nu * t) / scale)
        right = -(nu + mu) * x / sigma2 + log_ndtr((-x + nu * t) / scale)
        log_g = np.logaddexp(left, right)
        g = np.exp(log_g)
    _resolved(g, log_g)
    return g, log_g


def delayed_renewal(x0, xr, mu, sigma, t, delay, *, velocity=0, max_terms=100000):
    """Exact scalar event-count moments for a linearly moving boundary.

    Coefficients and boundary velocity are constant. After each hit, spend
    ``delay`` inactive, then reset xr above the boundary at that release time.
    Arrival n=k+1 has CDF F(x0+k*xr, mu-velocity, sigma, t-k*delay).
    The mean Jacobian is [x0, xr, mu, sigma, t, delay, velocity]. A strict
    term budget is checked before allocating; every feasible term is retained.
    """
    values = [_real(v) for v in (x0, xr, mu, sigma, t, delay, velocity)]
    if any(v.ndim != 0 or not np.isfinite(v) for v in values):
        raise ValueError("renewal inputs must be finite scalars")
    x0, xr, mu, sigma, t, delay, velocity = map(float, values)
    if min(x0, xr, sigma, t, delay) <= 0:
        raise ValueError("margins, sigma, time and delay must be strictly positive")
    if isinstance(max_terms, (bool, np.bool_)) or not isinstance(max_terms, (int, np.integer)):
        raise ValueError("max_terms must be a positive integer")
    if max_terms < 1:
        raise ValueError("max_terms must be a positive integer")
    # Exact input-ratio arithmetic avoids an off-by-one at t/ delay integers.
    tn, td = t.as_integer_ratio()
    dn, dd = delay.as_integer_ratio()
    numerator, denominator = tn * dd, td * dn
    terms = (numerator + denominator - 1) // denominator
    if terms > max_terms:
        raise ValueError("renewal term budget exceeded")
    k = np.arange(terms, dtype=np.float64)
    with np.errstate(over="raise", divide="raise", invalid="raise", under="ignore"):
        remaining = t - k * delay
        # Restore the final positive remainder if rounded multiplication erased it.
        remaining[-1] = (numerator - (terms - 1) * denominator) / (td * dd)
        distance = x0 + k * xr
        result = first_passage(distance, mu - velocity, sigma, remaining)
        fx, fm, fs, ft = result.jacobian.T
        jac = np.array([np.sum(fx), np.dot(k, fx), np.sum(fm), np.sum(fs),
                        np.sum(ft), -np.dot(k, ft), -np.sum(fm)])
        mean = np.sum(result.probability)
        second = np.dot(2 * k + 1, result.probability)
        intensity = np.sum(ft)
    _resolved(mean, second, intensity, jac)
    return RenewalResult(float(mean), float(second), float(intensity), jac,
                         result.probability.copy())
