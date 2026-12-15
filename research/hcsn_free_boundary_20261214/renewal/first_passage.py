"""Constant-coefficient Brownian first passage and deterministic-delay renewal.

This is a continuous-law reference, not the R12 Erlang model or a feedback
boundary solver. Gradients refer to the stated real-valued analytic functions;
binary64 value probabilities may underflow while their log gradients survive.
"""

from dataclasses import dataclass
import math

import numpy as np
from scipy.special import erfcx, log_ndtr, logsumexp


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


def _log_mills(y):
    """log M(y), log(1-y M(y)), y>0, avoiding the large-y subtraction.

    M(y)=Phi(-y)/phi(y). The alternating integral expansion of the remainder
    has error bounded by its first omitted term; 21 terms are used for y>=16.
    Keeping the remainder logarithmic also avoids premature underflow.
    """
    m = math.sqrt(math.pi / 2) * erfcx(y / math.sqrt(2))
    log_h = np.empty_like(y)
    large = y >= 16
    inv_square = (1 / y[large]) ** 2
    term = np.ones_like(inv_square)
    polynomial = term.copy()
    for n in range(1, 21):
        term *= -(2 * n + 1) * inv_square
        polynomial += term
    log_h[large] = -2 * np.log(y[large]) + np.log(polynomial)
    log_h[~large] = np.log(1 - y[~large] * m[~large])
    return np.log(m), log_h


def first_passage(x, mu, sigma, t):
    """P(inf{s: x + mu*s + sigma*W_s <= 0} <= t), with broadcasting.

    The last Jacobian axis is [x, mu, sigma, t]. ``log_jacobian`` is the
    derivative of log(probability), not the logarithm of a signed derivative.
    Inputs must be finite with x, sigma, t > 0. No probability clipping is used.
    Unrepresentable intermediate values raise FloatingPointError.
    """
    x, mu, sigma, t = _inputs(x, mu, sigma, t)
    with np.errstate(over="raise", divide="ignore", invalid="raise", under="ignore"):
        scale = sigma * np.sqrt(t)
        d1, d2 = (-x - mu * t) / scale, (-x + mu * t) / scale
        log_c = -0.5 * d1 * d1 - 0.5 * math.log(2 * math.pi)
        lx, ls, lt = np.log(x), np.log(sigma), np.log(t)
        log_r, log_fx, log_fs = (np.empty_like(x) for _ in range(3))
        sign_fs = np.ones_like(x)
        tail = d2 < 0
        lm, lh = _log_mills(-d2[tail])
        log_r[tail] = log_c[tail] + lm
        log_fx[tail] = (math.log(2) + log_c[tail] - np.log(scale[tail])
                       + np.logaddexp(lh, lx[tail] - np.log(scale[tail]) + lm))
        bracket, sign_fs[tail] = logsumexp(
            np.stack((lh, np.log(np.abs(d1[tail])) + lm)),
            b=np.stack((np.ones_like(lh), -np.sign(d1[tail]))),
            axis=0, return_sign=True)
        log_fs[tail] = (math.log(2) + lx[tail] + log_c[tail]
                       - 2 * ls[tail] - .5 * lt[tail] + bracket)
        other = ~tail
        log_r[other] = (-2 * (mu[other] / sigma[other])
                       * (x[other] / sigma[other]) + log_ndtr(d2[other]))
        log_fx[other] = np.logaddexp(
            math.log(2) + log_c[other] - np.log(scale[other]),
            math.log(2) + np.log(mu[other]) + log_r[other] - 2 * ls[other])
        log_fs[other] = np.logaddexp(
            math.log(2) + lx[other] + log_c[other] - 2 * ls[other] - .5 * lt[other],
            math.log(4) + np.log(mu[other]) + lx[other] + log_r[other] - 3 * ls[other])
        log_f = np.logaddexp(log_ndtr(d1), log_r)
        logs = np.stack((log_fx, math.log(2) + lx + log_r - 2 * ls,
                         log_fs, lx + log_c - ls - 1.5 * lt), axis=-1)
        signs = np.stack((-np.ones_like(x), -np.ones_like(x), sign_fs,
                          np.ones_like(x)), axis=-1)
        jac = signs * np.exp(logs)
        log_jac = signs * np.exp(logs - log_f[..., None])
        probability = np.exp(log_f)
    _resolved(probability, log_f, jac, log_jac)
    return FirstPassageResult(probability, log_f, jac, log_jac)


def discounted_first_passage(x, mu, sigma, t, q):
    """Return (E[exp(-q*tau) 1{tau<=t}], its log), for finite q >= 0."""
    x, mu, sigma, t = _inputs(x, mu, sigma, t)
    x, mu, sigma, t, q = np.broadcast_arrays(x, mu, sigma, t, _real(q))
    if not np.isfinite(q).all() or np.any(q < 0):
        raise ValueError("discount rate must be finite and nonnegative")
    with np.errstate(over="raise", divide="ignore", invalid="raise", under="ignore"):
        nu = np.hypot(mu, math.sqrt(2) * np.sqrt(q) * sigma)
        rate = np.empty_like(x)
        negative = mu < 0
        rate[negative] = np.exp(math.log(2) + np.log(q[negative])
                                - np.log(nu[negative] - mu[negative]))
        rate[~negative] = ((nu[~negative] + mu[~negative]) / sigma[~negative]
                           / sigma[~negative])
        # Preserve the small kappa-|mu| increment before forming standardized
        # distances. Rounding kappa first loses an O(sigma) CDF contribution
        # near the deterministic contact, even after rationalizing the tilt.
        scale = sigma * np.sqrt(t)
        increment = np.zeros_like(x)
        positive_q = q > 0
        increment[positive_q] = np.exp(
            math.log(2) + np.log(q[positive_q]) + np.log(scale[positive_q])
            - np.log(nu[positive_q] + np.abs(mu[positive_q])))
        d1 = (np.abs(mu) * t - x) / scale + increment
        d2 = -(np.abs(mu) * t + x) / scale - increment
        lm, _ = _log_mills(-d2)
        log_c = -.5 * d1 * d1 - .5 * math.log(2 * math.pi)
        log_g = -rate * x + np.logaddexp(log_ndtr(d1), log_c + lm)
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
