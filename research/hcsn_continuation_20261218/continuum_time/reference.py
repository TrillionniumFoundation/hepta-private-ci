"""Closed continuous renewal sums; no discrete recursion is used here."""

import math

import numpy as np
from scipy.special import ndtr


def evaluate(parameters, times):
    x0, xr, drift, sigma, refractory, horizon = map(float, parameters)
    times = np.asarray(times, dtype=np.float64)
    flux = np.zeros_like(times)
    count = np.zeros_like(times)
    flux_gradient = np.zeros(times.shape + (4,))
    count_gradient = np.zeros(times.shape + (4,))
    flux_time_derivative = np.zeros_like(times)
    for k in range(math.floor(horizon / refractory) + 1):
        duration = times - k * refractory
        live = duration > 0
        t = duration[live]
        x = x0 + k * xr
        scale = sigma * np.sqrt(t)
        z = (x + drift * t) / scale
        v = (x - drift * t) / scale
        phi = np.exp(-z * z / 2) / math.sqrt(2 * math.pi)
        reflected = math.exp(-2 * drift * x / sigma ** 2) * ndtr(-v)
        f = x * phi / (sigma * t ** 1.5)
        c = ndtr(-z) + reflected
        cx = -2 * phi / scale - 2 * drift * reflected / sigma ** 2
        ca = -2 * x * reflected / sigma ** 2
        cs = 2 * x * phi / (sigma * scale) + 4 * drift * x * reflected / sigma ** 3
        fx = f * (1 / x - (x + drift * t) / (sigma ** 2 * t))
        fa = -f * (x + drift * t) / sigma ** 2
        fs = f * (-1 / sigma + (x + drift * t) ** 2 / (sigma ** 3 * t))
        ft = f * (-1.5 / t + x * x / (2 * sigma ** 2 * t * t)
                  - drift * drift / (2 * sigma ** 2))
        flux[live] += f
        count[live] += c
        flux_gradient[live] += np.column_stack((fx, k * fx, fa, fs))
        count_gradient[live] += np.column_stack((cx, k * cx, ca, cs))
        flux_time_derivative[live] += ft
    return {"flux": flux, "count": count, "flux_gradient": flux_gradient,
            "count_gradient": count_gradient, "flux_time_derivative": flux_time_derivative}
