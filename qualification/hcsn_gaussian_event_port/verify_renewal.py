"""Gaussian initial margin, finite dead time and repeated fixed-distance Brownian reset."""

import itertools
import json
import math

import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr

from verify_port import hit_density, normal_density, tilted_halfspace


def event_weight(n, mean, noise, mu, sigma, horizon, discount, reset, refractory):
    delay = (n - 1) * refractory
    t = horizon - delay
    if t <= 0:
        if n == 1 and t == 0:
            return ndtr(-mean / noise), -normal_density(mean / noise) / noise
        return 0.0, 0.0
    distance = (n - 1) * reset
    v = math.sqrt(mu**2 + 2 * discount * sigma**2)
    s = sigma * math.sqrt(t)
    fixed_debt = 0.0
    above_mass = 0.0
    above_slope = 0.0
    for signed_v in (v, -v):
        k = (-mu + signed_v) / sigma**2
        intercept = -signed_v * t - distance
        scale = math.exp(k * distance)
        fixed_debt += scale * ndtr(intercept / s)
        mass, slope = tilted_halfspace(mean, noise, s, k, intercept)
        above_mass += scale * mass
        above_slope += scale * slope
    value = ndtr(-mean / noise) * fixed_debt + above_mass
    derivative = -normal_density(mean / noise) * fixed_debt / noise + above_slope
    discount_delay = math.exp(-discount * delay)
    return discount_delay * value, discount_delay * derivative


def measure_bins(density, horizon_steps, step):
    def transformed(u):
        return 2 * u * density(u * u)
    return np.array([
        quad(transformed, math.sqrt(i * step), math.sqrt((i + 1) * step), epsabs=2e-14, epsrel=1e-11)[0]
        for i in range(horizon_steps + 1)
    ])


def bounds(mean, noise, mu, sigma, horizon, discount, reset, refractory, step):
    """Bound each cumulative count time by rounding each active passage time down/up."""
    steps = round(horizon / step)
    atom = float(ndtr(-mean / noise))

    def initial_density(t):
        return math.exp(-discount * t) * hit_density(t, mean, noise, mu, sigma)

    def reset_density(t):
        score = (reset + mu * t) / (sigma * math.sqrt(t))
        return math.exp(-discount * t) * reset * normal_density(score) / (sigma * t**1.5)

    initial_bins = measure_bins(initial_density, steps, step)
    reset_bins = measure_bins(reset_density, steps, step)
    upper = initial_bins.copy()
    upper[0] += atom
    lower = np.r_[atom, initial_bins[:-1]]
    down_reset = reset_bins
    up_reset = np.r_[0.0, reset_bins[:-1]]
    rows = []
    for n in range(1, int(horizon / refractory) + 2):
        delay = (n - 1) * refractory
        if delay >= horizon and n > 1:
            rows.append((0.0, 0.0))
            break
        cutoff = round((horizon - delay) / step)
        assert abs(cutoff * step - (horizon - delay)) < 1e-12
        factor = math.exp(-discount * delay)
        rows.append((factor * lower[:cutoff + 1].sum(), factor * upper[:cutoff + 1].sum()))
        upper = np.convolve(upper, down_reset)[:steps + 1]
        lower = np.convolve(lower, up_reset)[:steps + 1]
    return rows


def run():
    totals = []
    max_width = [0.0, 0.0]
    max_slope_error = 0.0
    max_violation = 0.0
    case_count = 0
    sigma, noise, horizon, reset, refractory = .55, .14, 2.0, .20, .25
    for mean, mu, discount in itertools.product((-.1, .3), (-.25, 0, .18), (0.0, .12)):
        sample = (mean, noise, mu, sigma, horizon, discount, reset, refractory)
        brackets = [bounds(*sample, step=step) for step in (.01, .00125)]
        values = []
        for n in range(1, len(brackets[0]) + 1):
            value, derivative = event_weight(n, *sample)
            values.append(value)
            step = 1e-5
            up = event_weight(n, mean + step, *sample[1:])[0]
            down = event_weight(n, mean - step, *sample[1:])[0]
            max_slope_error = max(max_slope_error, abs(derivative - (up - down) / (2 * step)))
            for resolution, rows in enumerate(brackets):
                lo, hi = rows[n - 1]
                max_violation = max(max_violation, lo - value, value - hi)
                max_width[resolution] = max(max_width[resolution], hi - lo)
            assert -1e-12 <= value <= 1 + 1e-12 and derivative <= 1e-12
            case_count += 1
        assert np.max(np.diff(values)) <= 1e-12
        totals.append({"mean": mean, "drift": mu, "discount": discount,
                       "first_hit_weight": values[0], "total_expected_weight": sum(values),
                       "sum_interval_finest": [sum(e[k] for e in brackets[-1]) for k in (0, 1)]})
    assert max_violation < 2e-12 and max_slope_error < 3e-9
    assert max_width[1] < 0.15 * max_width[0]
    return {"parameter_rows": len(totals), "nth_event_checks": case_count,
            "quadrature_bracket_max_violation": max_violation, "mean_derivative_max_fd_error": max_slope_error,
            "grid_steps": [.01, .00125], "maximum_weight_bracket_width": max_width, "cases": totals}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
