"""Independent FP64 formulas for the restricted four-channel population."""

import math

import numpy as np

T, RESET = 0.5, 0.17


def evaluate(parameters):
    p = np.asarray(parameters, dtype=np.float64)
    if p.ndim != 2 or p.shape[1] != 4 or not np.isfinite(p).all():
        raise ValueError("finite N by 4 parameters required")
    if np.any(p <= 0) or np.any(p[:, 2] < 0.1):
        raise ValueError("positive parameters and refractory >= 0.1 required")
    values, jacobians = [], []
    for x, sigma, refractory, kappa in p:
        z = x / (sigma * math.sqrt(T))
        tail = math.erfc(z / math.sqrt(2))
        normal = math.exp(-z * z / 2) / math.sqrt(2 * math.pi)
        dz = -2 * z * tail
        row = [kappa * x * x, (1 - z * z) * tail + 2 * z * normal, 0.0, 0.0]
        jac = np.zeros((4, 4))
        jac[0] = (2 * kappa * x, 0, 0, x * x)
        jac[1] = (dz / (sigma * math.sqrt(T)), -dz * z / sigma, 0, 0)
        for k in range(6):
            duration, distance = T - k * refractory, x + k * RESET
            if duration <= 0:
                continue
            z = distance / (sigma * math.sqrt(duration))
            normal = math.exp(-z * z / 2) / math.sqrt(2 * math.pi)
            count = math.erfc(z / math.sqrt(2))
            rate = distance * normal / (sigma * duration ** 1.5)
            row[2] += count
            row[3] += rate
            jac[2] += (-2 * normal / (sigma * math.sqrt(duration)),
                       2 * z * normal / sigma, -k * rate, 0)
            jac[3] += (rate * (1 / distance - distance / (sigma * sigma * duration)),
                       rate * (z * z - 1) / sigma,
                       -k * rate * (z * z - 3) / (2 * duration), 0)
        values.append(row)
        jacobians.append(jac)
    return np.asarray(values), np.asarray(jacobians)
