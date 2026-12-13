"""Fixed-support reset identification from observed regenerative risk intervals.

This is a research likelihood, not the He-Xiong financial stopping solution.
The drift/noise, reset support, refractory delay and event identities are known.
Only the probability weights of the reset distribution are fitted.
"""

import numpy as np
from scipy.special import log_ndtr, logsumexp
from scipy.optimize import minimize


def log_kernel(times, events, speeds, support, sigma, refractory=0.0):
    """Return event density or administrative-censor survival, one row per interval."""
    raw_events = np.asarray(events)
    if (raw_events.dtype.kind not in 'biuf' or not np.all(np.isfinite(raw_events))
            or not np.all((raw_events == 0) | (raw_events == 1))):
        raise ValueError("event indicators must be finite booleans or zero/one")
    times, events, speeds, support = (
        np.asarray(times, dtype=float), raw_events.astype(bool),
        np.asarray(speeds, dtype=float), np.asarray(support, dtype=float),
    )
    if (times.ndim != 1 or events.shape != times.shape or speeds.shape != times.shape
            or support.ndim != 1 or len(support) < 2):
        raise ValueError("incompatible interval/support shapes")
    if (not all(np.all(np.isfinite(a)) for a in (times, speeds, support))
            or not np.isfinite(sigma) or not np.isfinite(refractory)
            or sigma <= 0 or refractory < 0 or np.any(times < 0)
            or np.any(speeds <= 0) or np.any(support <= 0)):
        raise ValueError("finite positive drift, support and noise are required")
    active = times - refractory
    if np.any(events & (active <= 0)):
        raise ValueError("an event cannot occur during a fixed refractory interval")
    out = np.zeros((len(times), len(support)))
    x = support[None, :]
    if np.any(events):
        t, v = active[events, None], speeds[events, None]
        out[events] = (np.log(x) - np.log(sigma) - 0.5 * np.log(2 * np.pi)
                       - 1.5 * np.log(t) - (x - v * t)**2 / (2 * sigma**2 * t))
    censored = (~events) & (active > 0)
    if np.any(censored):
        t, v = active[censored, None], speeds[censored, None]
        a = log_ndtr((x - v * t) / (sigma * np.sqrt(t)))
        b = 2 * v * x / sigma**2 + log_ndtr((-x - v * t) / (sigma * np.sqrt(t)))
        if np.any(b >= a):
            raise FloatingPointError("survival subtraction unresolved in this precision")
        out[censored] = a + np.log(-np.expm1(b - a))
    if not np.all(np.isfinite(out)):
        raise FloatingPointError("nonfinite event or censor log likelihood")
    return out


def normalize_rows(logk):
    """Positive row scaling changes only the constant term of the objective."""
    logk = np.asarray(logk, dtype=float)
    if logk.ndim != 2 or not np.all(np.isfinite(logk)):
        raise ValueError("a finite log-kernel matrix is required")
    offsets = logk.max(axis=1)
    return np.exp(logk - offsets[:, None]), offsets


def validate_matrix(matrix):
    matrix = np.asarray(matrix, dtype=float)
    if (matrix.ndim != 2 or min(matrix.shape) == 0
            or not np.all(np.isfinite(matrix)) or np.any(matrix < 0)
            or np.any(np.max(matrix, axis=1) == 0)):
        raise ValueError("a nonempty finite nonnegative kernel with nonzero rows is required")
    return matrix


def validate_weights(weights, count):
    weights = np.asarray(weights, dtype=float)
    if (weights.shape != (count,) or not np.all(np.isfinite(weights)) or np.any(weights < 0)
            or abs(weights.sum() - 1) > 1e-10):
        raise ValueError("weights must be on the probability simplex")
    return weights


def evaluate(matrix, weights, offsets=None, hessian=True, validate=True):
    if validate:
        matrix = validate_matrix(matrix)
        weights = validate_weights(weights, matrix.shape[1])
    if offsets is not None:
        offsets = np.asarray(offsets, dtype=float)
        if offsets.shape != (len(matrix),) or not np.all(np.isfinite(offsets)):
            raise ValueError("finite per-row log offsets are required")
    p = matrix @ weights
    if np.any(p <= 0) or not np.all(np.isfinite(p)):
        raise FloatingPointError("a recorded row has zero model probability")
    ratios = matrix / p[:, None]
    grad = -ratios.mean(axis=0)
    hess = ratios.T @ ratios / len(matrix) if hessian else None
    loss = -np.log(p).mean() - (0 if offsets is None else offsets.mean())
    gap = float(grad @ weights - grad.min())
    return float(loss), grad, hess, gap


def newton_simplex(matrix, tolerance=1e-8, max_steps=200):
    """Feasible active-set Newton with Armijo and Frank-Wolfe fallback.

    The gap uses every simplex coordinate, including zero-weight components.
    It is an exact-real convex objective-gap bound; floating arithmetic here
    is independently checked numerically, not an outward-rounded proof.
    """
    matrix = validate_matrix(matrix)
    k = matrix.shape[1]
    w = np.full(k, 1 / k)
    trace = []
    for iteration in range(max_steps + 1):
        loss, g, h, gap = evaluate(matrix, w, validate=False)
        trace.append([iteration, loss, gap])
        if gap <= tolerance or iteration == max_steps:
            break
        free = np.flatnonzero((w > 1e-13) | (g < g @ w - tolerance / 10))
        d = np.zeros(k)
        for _ in range(k):
            hf = h[np.ix_(free, free)]
            ones = np.ones(len(free))
            try:
                inv = np.linalg.solve(hf, np.column_stack((g[free], ones)))
                df = -inv[:, 0] + inv[:, 1] * inv[:, 0].sum() / inv[:, 1].sum()
            except np.linalg.LinAlgError:
                df = np.full(len(free), np.nan)
            bad = (w[free] <= 1e-13) & (df < 0)
            if not np.any(bad):
                d[free] = df
                break
            free = free[~bad]
        if not np.all(np.isfinite(d)) or g @ d >= -1e-16 or len(free) < 2:
            d = -w.copy()
            d[np.argmin(g)] += 1
        negative = d < 0
        step = min(1.0, float(np.min(-w[negative] / d[negative])))
        for _ in range(60):
            candidate = w + step * d
            if np.min(candidate) >= -1e-13:
                candidate = np.maximum(candidate, 0)
                candidate /= candidate.sum()
                try:
                    loss2 = evaluate(matrix, candidate, hessian=False, validate=False)[0]
                except FloatingPointError:
                    loss2 = np.inf
                if loss2 <= loss + 1e-4 * step * (g @ d) + 2e-15:
                    w = candidate
                    break
            step *= 0.5
        else:
            raise ArithmeticError("feasible descent was not resolved")
    return w, np.asarray(trace)


def em_simplex(matrix, tolerance=1e-8, max_steps=10000):
    """Mixture EM; iterative and supervised by event/censor observations."""
    matrix = validate_matrix(matrix)
    w = np.full(matrix.shape[1], 1 / matrix.shape[1])
    trace = []
    for iteration in range(max_steps + 1):
        loss, g, _, gap = evaluate(matrix, w, hessian=False, validate=False)
        trace.append([iteration, loss, gap])
        if gap <= tolerance or iteration == max_steps:
            break
        w *= -g
        w /= w.sum()
    return w, np.asarray(trace)


def slsqp_simplex(matrix, tolerance=1e-8, max_steps=1000):
    matrix = validate_matrix(matrix)
    k = matrix.shape[1]
    result = minimize(lambda w: evaluate(matrix, w, hessian=False, validate=False)[:2],
                      np.full(k, 1 / k), jac=True, method="SLSQP",
                      bounds=[(0, 1)] * k,
                      constraints={"type": "eq", "fun": lambda w: w.sum() - 1,
                                   "jac": lambda w: np.ones(k)},
                      options={"ftol": 1e-13, "maxiter": max_steps})
    w = np.maximum(result.x, 0)
    w /= w.sum()
    return w, {"success": bool(result.success), "iterations": int(result.nit),
               "message": str(result.message), "gap": evaluate(matrix, w)[3],
               "quality_pass": evaluate(matrix, w)[3] <= tolerance}


def sample_intervals(seed, count, support, weights, sigma=0.6, refractory=0.12):
    """Synthetic post-reset episodes, with independent administrative censoring."""
    rng = np.random.default_rng(seed)
    latent = rng.choice(len(support), size=count, p=weights)
    distances = np.asarray(support)[latent]
    speeds = rng.choice([0.8, 1.4], size=count)
    hit = rng.wald(distances / speeds, distances**2 / sigma**2) + refractory
    censor = rng.uniform(0.25, 3.5, size=count)
    return {"times": np.minimum(hit, censor), "events": hit <= censor,
            "speeds": speeds, "latent_reset": latent, "uncensored_hit": hit,
            "censor": censor}


def renewal_moments(support, weights, speed, sigma=0.6, refractory=0.12):
    mean_reset = float(np.dot(support, weights))
    var_reset = float(np.dot(np.asarray(support)**2, weights) - mean_reset**2)
    mean = refractory + mean_reset / speed
    variance = sigma**2 * mean_reset / speed**3 + var_reset / speed**2
    return {"mean_interval": mean, "variance_interval": variance,
            "limiting_rate": 1 / mean, "limiting_count_fano": variance / mean**2}


def nll(logk, weights):
    logk = np.asarray(logk, dtype=float)
    if logk.ndim != 2 or min(logk.shape) == 0 or not np.all(np.isfinite(logk)):
        raise ValueError("a finite nonempty log-kernel matrix is required")
    weights = validate_weights(weights, logk.shape[1])
    return float(-logsumexp(logk + np.log(weights, where=weights > 0,
                                        out=np.full_like(weights, -np.inf))[None, :], axis=1).mean())
