"""Two-event physical features and their analytic physical Jacobian."""

import numpy as np
from scipy.special import erfc, ndtr


def physical_features(physical, protocol):
    physical = np.asarray(physical, dtype=np.float64)
    populations = protocol["dimensions"]["populations"]
    if physical.ndim != 3 or physical.shape[:2] != (populations, 4):
        raise ValueError("physical parameters must have shape (populations, 4, examples)")
    lower = np.asarray(protocol["physical_box"]["lower"])[None, :, None]
    upper = np.asarray(protocol["physical_box"]["upper"])[None, :, None]
    if not np.isfinite(physical).all() or np.any(physical <= lower) or np.any(physical >= upper):
        raise ValueError("target outside the strict physical box")
    x, sigma, refractory, kappa = (physical[:, index] for index in range(4))
    horizon, reset = protocol["physics"]["horizon"], protocol["physics"]["reset_margin"]
    duration = horizon - refractory
    if np.any(refractory <= horizon / 2) or np.any(duration <= 0):
        raise ValueError("two-event open chart required")
    w, v = x / (sigma * np.sqrt(horizon)), (x + reset) / (sigma * np.sqrt(duration))
    pw, pv = np.exp(-w * w / 2) / np.sqrt(2 * np.pi), np.exp(-v * v / 2) / np.sqrt(2 * np.pi)
    first = erfc(w / np.sqrt(2))
    result = np.stack((kappa * x * x, (1 - w * w) * first + 2 * w * pw,
                       first + erfc(v / np.sqrt(2)), w * pw / horizon + v * pv / duration), axis=1)
    if not np.isfinite(result).all():
        raise ValueError("nonfinite physical-target features")
    return result.reshape(4 * populations, -1)


def physical_jacobian(theta, horizon, reset):
    x, sigma, refractory, kappa = np.asarray(theta, dtype=np.float64)
    duration = horizon - refractory
    w, v = x / (sigma * np.sqrt(horizon)), (x + reset) / (sigma * np.sqrt(duration))
    pw, pv = np.exp(-w * w / 2) / np.sqrt(2 * np.pi), np.exp(-v * v / 2) / np.sqrt(2 * np.pi)
    risk_w = -4 * w * ndtr(-w)
    return np.array([
        [2 * kappa * x, 0, 0, x * x],
        [risk_w / (sigma * np.sqrt(horizon)), -risk_w * w / sigma, 0, 0],
        [-2 * pw / (sigma * np.sqrt(horizon)) - 2 * pv / (sigma * np.sqrt(duration)),
         2 * (w * pw + v * pv) / sigma, -v * pv / duration, 0],
        [pw * (1 - w * w) / (horizon * sigma * np.sqrt(horizon))
         + pv * (1 - v * v) / (duration * sigma * np.sqrt(duration)),
         -(w * pw * (1 - w * w) / horizon + v * pv * (1 - v * v) / duration) / sigma,
         v * pv * (3 - v * v) / (2 * duration**2), 0]], dtype=np.float64)
