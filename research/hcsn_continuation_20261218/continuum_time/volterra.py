"""Exact-space limit of the existing cold, integer-delay time update."""

import math

import numpy as np

PARAMETER_NAMES = ("initial_margin", "reset_margin", "drift", "sigma")


def density_and_partials(distance, drift, sigma, times):
    """Zero-extended first-hit density and distance/drift/diffusion partials."""
    times = np.asarray(times, dtype=np.float64)
    density = np.zeros_like(times)
    partials = np.zeros(times.shape + (3,), dtype=np.float64)
    live = times > 0
    t = times[live]
    z = distance + drift * t
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        f = np.exp(math.log(distance / (sigma * math.sqrt(2 * math.pi)))
                   - 1.5 * np.log(t) - z * z / (2 * sigma * sigma * t))
        density[live] = f
        partials[live, 0] = f * (1 / distance - z / (sigma * sigma * t))
        partials[live, 1] = -f * z / (sigma * sigma)
        partials[live, 2] = f * (-1 / sigma + z * z / (sigma ** 3 * t))
    return density, partials


def apply_delayed(values, kernel, step, delay):
    """Apply A_h to scalar or trailing-vector samples, with the original index."""
    values = np.asarray(values, dtype=np.float64)
    result = np.zeros_like(values)
    for n in range(delay + 2, len(values)):
        m = n - delay
        result[n] = step * np.tensordot(kernel[m - 1:0:-1], values[1:m], axes=1)
    return result


def solve(parameters, steps):
    x0, xr, drift, sigma, refractory, horizon = map(float, parameters)
    if (not all(math.isfinite(v) for v in parameters)
            or min(x0, xr, sigma, refractory, horizon) <= 0
            or type(steps) is not int or not 1 <= steps <= 4096):
        raise ValueError("finite physical parameters, positive scales and 1..4096 integer steps required")
    step = horizon / steps
    ratio = refractory / step
    delay = round(ratio)
    if not 1 <= delay <= steps or abs(ratio - delay) > 64 * np.finfo(float).eps * max(1, ratio):
        raise ValueError("this finite map requires fixed refractory = integer delay * step")
    times = np.arange(steps + 1, dtype=np.float64) * step
    source, source_three = density_and_partials(x0, drift, sigma, times)
    kernel, kernel_three = density_and_partials(xr, drift, sigma, times)
    source_gradient = np.column_stack((source_three[:, 0], np.zeros(steps + 1),
                                       source_three[:, 1], source_three[:, 2]))
    kernel_gradient = np.column_stack((np.zeros(steps + 1), kernel_three[:, 0],
                                       kernel_three[:, 1], kernel_three[:, 2]))
    flux, flux_gradient = source.copy(), source_gradient.copy()
    for n in range(delay + 2, steps + 1):
        m = n - delay
        reverse = slice(m - 1, 0, -1)
        flux[n] += step * np.dot(flux[1:m], kernel[reverse])
        flux_gradient[n] += step * (kernel[reverse] @ flux_gradient[1:m]
                                     + flux[1:m] @ kernel_gradient[reverse])
    count = np.concatenate(([0.0], step * np.cumsum((flux[:-1] + flux[1:]) / 2)))
    count_gradient = np.vstack((np.zeros(4),
                                step * np.cumsum((flux_gradient[:-1] + flux_gradient[1:]) / 2, axis=0)))
    arrays = (flux, flux_gradient, count, count_gradient)
    if not all(np.isfinite(a).all() for a in arrays):
        raise ArithmeticError("nonfinite Volterra result")
    row_norm = float(step * kernel[1:steps - delay].sum())
    return {"times": times, "flux": flux, "count": count,
            "flux_gradient": flux_gradient, "count_gradient": count_gradient,
            "source": source, "kernel": kernel, "source_gradient": source_gradient,
            "kernel_gradient": kernel_gradient, "step": step, "delay": delay,
            "operator_row_norm": row_norm}
