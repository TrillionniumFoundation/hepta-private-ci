"""Frozen HX vs a moving log barrier. See MOVING_ZH.md for error controls.

No training data, fitted weights or external services are used. Run from this
directory via OPENBLAS_NUM_THREADS=1 python3 moving.py.
"""

import json

import numpy as np
from scipy.special import log_ndtr, ndtr

import flow


def union(p):
    """Probability of at least one hit for two independent, identical drives."""
    return p * (2 - p)


def linear(x, drift, sigma, horizon):
    """First hit at zero, with drift already relative to the linear barrier."""
    if sigma <= 0 or horizon <= 0:
        raise ValueError("positive sigma and horizon required")
    if x <= 0:
        return 1.0
    s = sigma * np.sqrt(horizon)
    image = log_ndtr((drift * horizon - x) / s) - 2 * drift * x / sigma**2
    return float(ndtr((-x - drift * horizon) / s) + np.exp(image))


def _segments(t, b, mu, sigma):
    t, b = np.asarray(t, dtype=float), np.asarray(b, dtype=float)
    if t.ndim != 1 or b.shape != t.shape or t.size < 2:
        raise ValueError("expected paired one-dimensional knots")
    if not np.all(np.isfinite([*t, *b, mu, sigma])) or sigma <= 0:
        raise ValueError("non-finite input or non-positive volatility")
    dt = np.diff(t)
    if t[0] != 0 or b[0] != 0 or np.any(dt <= 0):
        raise ValueError("use strictly increasing times and initial knot (0, 0)")
    return dt, mu - np.diff(b) / dt


def envelopes(x, mu, sigma, t, b):
    """Analytic envelopes of a fixed piecewise linear log barrier."""
    _segments(t, b, mu, sigma)
    rates = np.asarray(b)[1:] / np.asarray(t)[1:]
    displacement = [linear(x - d, mu, sigma, t[-1]) for d in (min(b), max(b))]
    cone = [linear(x, mu - v, sigma, t[-1]) for v in (min(rates), max(rates))]
    return dict(displacement=displacement, cone=cone)


def _killed_tail(x, y, drift, sigma, dt):
    """Pr[no hit AND end >= y | start x], x and y nonnegative."""
    step = sigma * np.sqrt(dt)
    z = (drift * dt - x - y) / step
    power = -2 * drift * x / sigma**2
    # Use the log-CDF when a large tilt could overwhelm the image tail.
    image = (np.exp(log_ndtr(z) + power) if np.max(power) > 32
             else np.exp(power) * ndtr(z))
    return ndtr((drift * dt + x - y) / step) - image


def bracket(x, mu, sigma, t, b, *, intervals=2400, limit=2.4):
    """Monotone survival step bounds on every segment, including the tail.

    These bound spatial discretization in exact arithmetic. Ordinary float64
    computations are not directed-rounding enclosures.
    """
    dt, nu = _segments(t, b, mu, sigma)
    if x <= 0:
        return [1.0, 1.0]
    if len(dt) == 1:
        exact = linear(x, nu[0], sigma, dt[0])
        return [exact, exact]
    if intervals < 2 or limit <= 0:
        raise ValueError("invalid spatial grid")
    grid = np.linspace(0, limit, intervals + 1)
    final = _killed_tail(grid, 0.0, nu[-1], sigma, dt[-1])
    bounds = np.column_stack((final, final))
    for i in range(len(dt) - 2, -1, -1):
        # Step functions on [grid[j], grid[j+1]). Beyond the last knot
        # keep the last lower value and the exact upper envelope 1.
        levels = np.column_stack((bounds[:, 0], np.r_[bounds[1:, 1], 1.0]))
        jumps = np.diff(levels, axis=0, prepend=np.zeros((1, 2)))
        start = grid if i else np.array([x])
        bounds = np.empty((start.size, 2))
        for j in range(0, len(start), 128):
            xx = start[j:j+128, None]
            tails = _killed_tail(xx, grid[None, :], nu[i], sigma, dt[i])
            bounds[j:j+128] = tails @ jumps
    low, high = 1 - bounds[0, ::-1]
    if not 0 <= low <= high <= 1:
        raise ArithmeticError("invalid numerical survival bounds")
    return [float(low), float(high)]


def bridge(x, mu, sigma, t, b, *, samples, seed):
    """Conditional hit and score derivatives for a fixed, deterministic wire.

    Directions are an added linear slope v*t, then each noninitial knot.
    Score clipping has a separate Gaussian tail allowance in score_radius.
    """
    dt, nu = _segments(t, b, mu, sigma)
    if samples < 1:
        raise ValueError("positive sample count required")
    sigmas = score_scales(dt, sigma)
    if x <= 0:
        return 1.0, np.zeros_like(sigmas)
    rng = np.random.default_rng(seed)
    total = 0.0
    weighted = np.zeros_like(sigmas)
    for offset in range(0, samples, 32768):
        size = min(samples - offset, 32768)
        start = np.full(size, x)
        survival = np.ones(size)
        scores = np.zeros((len(sigmas), size))
        for i, (step, drift) in enumerate(zip(dt, nu)):
            variance = sigma**2 * step
            noise = np.sqrt(variance) * rng.standard_normal(size)
            end = start + drift * step + noise
            scores[0] -= noise / sigma**2
            scores[i + 1] -= noise / variance
            if i:
                scores[i] += noise / variance
            q = 2 * np.maximum(start, 0) * np.maximum(end, 0) / variance
            survival *= -np.expm1(-q)
            start = end
        hit = 1 - survival
        total += hit.sum()
        cap = 6 * sigmas[:, None]
        weighted += np.clip(scores, -cap, cap) @ hit
    return float(total / samples), weighted / samples


def score_scales(dt, sigma):
    """Standard deviations of the unweighted Gaussian likelihood scores."""
    variances = np.r_[dt.sum(), 1 / dt]
    variances[1:-1] += 1 / dt[1:]
    return np.sqrt(variances) / sigma


def score_radius(dt, sigma, samples, cases, alpha):
    """Simultaneous Bernstein bound and tail bias, separately from hit CIs."""
    scales = score_scales(dt, sigma)
    u = np.log(2 * cases * len(scales) / alpha)
    tail = 2 * np.exp(-18) / np.sqrt(2 * np.pi)
    return scales * (np.sqrt(2 * u / samples) + 24 * u / (3 * samples) + tail)


def recorded_wire(horizon):
    """Prescribed coupled two-cell experiment, interpolated in log space."""
    params = dict(win=np.array([[1.0, -1.0]]), b=np.zeros(2),
                  w=np.array([[0.0, 0.4], [0.4, 0.0]]),
                  out=np.zeros((4, 1)), bias=np.zeros(1))
    inputs = np.array([1., 1., -1., -1., 1., 1.])[None, :, None]
    wire = flow.run("hx", params, inputs)[3]["wire"][0]
    b = np.vstack((np.zeros(2), flow.SCALE * wire))
    raw_time = flow.DT * np.arange(len(b))
    if not 0 < horizon <= raw_time[-1]:
        raise ValueError("requested horizon lies outside the recorded wire")
    t = np.r_[raw_time[raw_time < horizon], horizon]
    return t, [np.interp(t, raw_time, col) for col in b.T]


def checks():
    h = flow.HX0
    x, sigma, horizon = flow.D, h.sigma, h.m
    mu = h.r - h.delta - 0.5 * sigma**2
    t, observed = recorded_wire(horizon)
    f0 = float(h.hit(x))
    np.testing.assert_allclose(linear(x, mu, sigma, horizon), f0, atol=1e-14, rtol=0)
    cases = [("flat", 0.), ("rise", 0.1), ("fall", -0.1), ("cell0", None), ("cell1", None)]
    n, alpha = 2**20, .001
    radius = np.sqrt(np.log(2 * len(cases) / alpha) / (2 * n))
    widths = score_radius(np.diff(t), sigma, n, len(cases), alpha)
    report = dict(score_family_alpha=alpha, score_half_widths=widths.tolist(),
                  x=x, mu=mu, sigma=sigma, times=t.tolist(), frozen_F=f0,
                  frozen_P=union(f0), samples_per_case=n, family_alpha=alpha,
                  hoeffding_radius=float(radius), cases={})
    for index, (name, slope) in enumerate(cases):
        b = slope * t if slope is not None else observed[index - 3]
        env = envelopes(x, mu, sigma, t, b)
        lo, hi = bracket(x, mu, sigma, t, b)
        mean, scores = bridge(x, mu, sigma, t, b, samples=n, seed=4120 + index)
        if np.any(scores + widths < 0):
            raise AssertionError(f"score conflicts with barrier monotonicity for {name}")
        ref_gradient = None
        ref = None if slope is None else linear(x, mu - slope, sigma, horizon)
        if ref is not None:
            nu = mu - slope
            z = (nu * horizon - x) / (sigma * np.sqrt(horizon))
            ref_gradient = float(2 * x / sigma**2 * np.exp(-2 * nu * x / sigma**2) * ndtr(z))
            if abs(scores[0] - ref_gradient) > widths[0]:
                raise AssertionError(f"linear score mismatch for {name}")
            if not lo <= ref <= hi or abs(ref - mean) > radius:
                raise AssertionError((name, ref, lo, hi, mean))
        if lo > mean + radius or hi < mean - radius:
            raise AssertionError(f"disjoint bridge and quadrature bounds for {name}")
        if any(lo > u + 1e-13 or hi < l - 1e-13 for l, u in env.values()):
            raise AssertionError(f"inconsistent envelopes for {name}")
        if slope is None and lo <= f0 <= hi:
            raise AssertionError(f"wire effect unresolved for {name}")
        report["cases"][name] = dict(
            log_barrier=b.tolist(), linear_reference=ref, analytic_F=env,
            chord_F=linear(x, mu - b[-1] / horizon, sigma, horizon),
            exact_linear_dF_dv=ref_gradient, bridge_dF_dv=float(scores[0]),
            bridge_dF_dknots=scores[1:].tolist(),
            bridge_F=mean, quadrature_F=[lo, hi], quadrature_P=[union(lo), union(hi)],
            F_minus_frozen=[lo - f0, hi - f0],
            P_minus_frozen=[union(lo) - union(f0), union(hi) - union(f0)],
        )
    return report


if __name__ == "__main__":
    print(json.dumps(checks(), indent=2, allow_nan=False))
