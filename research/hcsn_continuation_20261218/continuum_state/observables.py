"""New observations of saved flux; no renewal solver or graph modification."""

import numpy as np
from scipy.special import ndtr


def killed_moments(times, margin, drift, sigma):
    """Return exact-space killed Gaussian moments of orders zero, one and two."""
    times = np.asarray(times, dtype=np.float64)
    if (not np.isfinite(times).all() or np.any(times <= 0)
            or margin <= 0 or sigma <= 0):
        raise ValueError("positive times, margin and sigma required")
    scale = sigma * np.sqrt(times)
    positive = margin + drift * times
    reflected = -margin + drift * times
    image = np.exp(-2 * drift * margin / sigma**2)

    def truncated(mean):
        z = mean / scale
        cdf = ndtr(z)
        pdf = np.exp(-0.5 * z * z) / np.sqrt(2 * np.pi)
        return np.stack((cdf, mean * cdf + scale * pdf,
                         (mean * mean + scale * scale) * cdf
                         + mean * scale * pdf), axis=-1)

    return truncated(positive) - image * truncated(reflected)


def killed_density(times, start, position, drift, sigma):
    times = np.asarray(times, dtype=np.float64)
    if (not np.isfinite(times).all() or np.any(times <= 0)
            or min(start, position, sigma) <= 0):
        raise ValueError("positive time and interior positions required")
    logarithm = (-0.5 * np.log(2 * np.pi * sigma**2 * times)
                 - (position - start - drift * times)**2 / (2 * sigma**2 * times))
    return np.exp(logarithm) * (-np.expm1(-2 * start * position / (sigma**2 * times)))


def observe(parameters, source_flux):
    """Apply the original interior-node release sum to retained J_h values."""
    x0, reset, drift, sigma, refractory, horizon = map(float, parameters)
    flux = np.asarray(source_flux, dtype=np.float64)
    steps = flux.size - 1
    if flux.ndim != 1 or steps <= 0 or not np.isfinite(flux).all() or np.any(flux < 0):
        raise ValueError("finite nonnegative saved flux vector required")
    h = horizon / steps
    delay = round(refractory / h)
    if not 1 <= delay < steps or abs(delay * h - refractory) > 1e-14:
        raise ValueError("fixed positive aligned delay and T > r required")
    end = steps - delay
    indices = np.arange(1, end, dtype=np.int64)
    ages = (end - indices) * h
    moments = killed_moments(ages, reset, drift, sigma)
    density = killed_density(ages, reset, reset, drift, sigma)
    kernel = np.column_stack((moments[:, 0], density, moments[:, 2]))
    weights = h * flux[indices]
    products = weights[:, None] * kernel
    initial_moments = killed_moments(horizon, x0, drift, sigma)
    initial = np.array([initial_moments[0],
                        killed_density(horizon, x0, reset, drift, sigma),
                        initial_moments[2]], dtype=np.float64)
    raw = initial + products.sum(axis=0)
    atom = 0.5 * h * flux[end]
    queue = flux[end:steps + 1].copy()
    refractory_mass = h * (0.5 * queue[0] + queue[1:-1].sum() + 0.5 * queue[-1])
    weak = raw[[0, 2]] + atom * np.array([1.0, reset**2])
    values = {
        "active_mass": float(raw[0]),
        "reset_density": float(raw[1]),
        "second_moment": float(raw[2]),
        "halfweight_atom": float(atom),
        "refractory_trapezoid": float(refractory_mass),
        "weak_active_mass": float(weak[0]),
        "weak_second_moment": float(weak[1]),
        "uncorrected_total_mass": float(raw[0] + refractory_mass),
        "weak_total_mass": float(weak[0] + refractory_mass),
    }
    arrays = {"release_indices": indices, "release_ages": ages,
              "source_release_weights": weights, "kernel_moments_0_1_2": moments,
              "kernel_active_density_moment2": kernel, "weighted_kernel_products": products,
              "initial_active_density_moment2": initial, "raw_active_density_moment2": raw,
              "queue": queue, "weak_active_moment2": weak}
    return values, arrays
