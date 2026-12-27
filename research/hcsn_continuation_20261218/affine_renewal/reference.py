"""Independent arbitrary-precision and regenerative-sampling reference."""

import mpmath as mp
import numpy as np


def cdf(x, a, sigma, t):
    if t <= 0:
        return mp.mpf(0)
    scale = sigma * mp.sqrt(2 * t)
    return (mp.erfc((x + a * t) / scale)
            + mp.exp(-2 * a * x / sigma ** 2) * mp.erfc((x - a * t) / scale)) / 2


def density(x, a, sigma, t):
    if t <= 0:
        return mp.mpf(0)
    return x / (sigma * mp.sqrt(2 * mp.pi * t ** 3)) * mp.exp(-(x + a * t) ** 2 / (2 * sigma ** 2 * t))


def statistics(parameters):
    x0, xr, a, sigma, r, horizon = parameters
    tails, rates, ks = [], [], []
    for k in range(int(mp.floor(horizon / r)) + 1):
        duration = horizon - k * r
        if duration > 0:
            tails.append(cdf(x0 + k * xr, a, sigma, duration))
            rates.append(density(x0 + k * xr, a, sigma, duration))
            ks.append(k)
    mean = mp.fsum(tails)
    variance = mp.fsum((2 * k + 1) * f for k, f in zip(ks, tails)) - mean ** 2
    return {"mean_count": mean, "intensity": mp.fsum(rates), "variance": variance}


def sample_counts(parameters, samples, seed):
    x0, xr, a, sigma, r, horizon = parameters
    rng = np.random.default_rng(seed)

    def first_hit(x):
        if a == 0:
            return (x / (sigma * rng.normal(size=samples))) ** 2
        times = rng.wald(x / abs(a), x * x / (sigma * sigma), size=samples)
        if a > 0:
            times[rng.random(samples) > np.exp(-2 * a * x / sigma ** 2)] = np.inf
        return times

    times = first_hit(x0)
    counts = np.zeros(samples, dtype=np.uint16)
    for _ in range(int(np.floor(horizon / r)) + 1):
        counts += times <= horizon
        times = times + r + first_hit(xr)
    return counts
