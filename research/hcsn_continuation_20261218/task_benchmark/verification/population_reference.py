"""Fresh scalar formulas for auditing saved physical inputs, not model replay."""

import itertools
import math

import numpy as np


def expected_panel(protocol):
    names = ("x", "sigma", "refractory", "kappa")
    bounds = np.array([protocol["box"][name] for name in names])
    lower, upper = bounds[:, 0], bounds[:, 1]
    points = list(itertools.product(*bounds))
    panel = protocol["panel"]
    points.extend(np.random.default_rng(protocol["seed"]).uniform(
        lower, upper, size=(panel["uniform_random_count"], 4)))
    for cutoff in panel["cutoff_refractory"]:
        for offset in panel["cutoff_offsets"]:
            refractory = cutoff + offset
            if lower[2] <= refractory <= upper[2]:
                for x, sigma, kappa in panel["cutoff_x_sigma_kappa"]:
                    points.append([x, sigma, refractory, kappa])
    for logit in panel["logit_saturation_values"]:
        points.append(lower + (upper - lower) / (1 + np.exp(-logit)))
    return np.asarray(points, dtype=np.float64)


def reference(parameters, horizon, reset_margin):
    output = np.zeros((len(parameters), 4), dtype=np.float64)
    jacobian = np.zeros((len(parameters), 4, 4), dtype=np.float64)
    for i, (x, sigma, refractory, kappa) in enumerate(parameters):
        root_time = math.sqrt(horizon)
        z = x / sigma / root_time
        normal = math.exp(-z * z / 2) / math.sqrt(2 * math.pi)
        tail = math.erfc(z / math.sqrt(2)) / 2
        output[i, 0] = kappa * x ** 2
        output[i, 1] = 2 * ((1 - z * z) * tail + z * normal)
        jacobian[i, 0, 0], jacobian[i, 0, 3] = 2 * kappa * x, x * x
        jacobian[i, 1, 0] = -4 * z * tail / sigma / root_time
        jacobian[i, 1, 1] = 4 * z * z * tail / sigma
        for k in range(6):
            duration = horizon - k * refractory
            if duration <= 0:
                continue
            distance = x + k * reset_margin
            z = distance / sigma / math.sqrt(duration)
            normal = math.exp(-z * z / 2) / math.sqrt(2 * math.pi)
            output[i, 2] += math.erfc(z / math.sqrt(2))
            output[i, 3] += z * normal / duration
            jacobian[i, 2, 0] -= 2 * normal / sigma / math.sqrt(duration)
            jacobian[i, 2, 1] += 2 * z * normal / sigma
            jacobian[i, 2, 2] -= k * z * normal / duration
            jacobian[i, 3, 0] += normal * (1 - z * z) / sigma / duration ** 1.5
            jacobian[i, 3, 1] += z * normal * (z * z - 1) / sigma / duration
            jacobian[i, 3, 2] += k * z * normal * (3 - z * z) / (2 * duration * duration)
    return output, jacobian
