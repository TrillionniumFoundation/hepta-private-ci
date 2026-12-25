"""Full-renewal sensitivities of six continuous physical parameters.

The pinned upstream forward is unchanged. Delays are continuous in its Gaussian
reset kernel; no integer FIFO delay is differentiated by this implementation.
"""
from dataclasses import replace

import numpy as np

from moving_boundary_volterra import gaussian, rows, source, validate


PARAMETERS = ("drift", "sigma", "length", "initial", "reset", "delay")


def source_partial(t, birth, point, model, boundary, parameter, point_parameter=None):
    """Partial of g at fixed observation time and prescribed boundary."""
    elapsed = np.asarray(t - birth, dtype=float)
    result = np.zeros(elapsed.shape + (2,))
    valid = elapsed > 1e-13  # Same numerical short-time convention as upstream.
    if not np.any(valid):
        return result
    u = elapsed[valid][..., None]
    wall_ids = np.array([0.0, 1.0])
    walls = boundary.value(t) + model.length * wall_ids
    distance = point - walls
    coefficient = distance / u + boundary.velocity(t)
    displacement = distance + model.drift * u
    density = gaussian(displacement, u, model.sigma)
    if parameter == "drift":
        derivative = -coefficient * displacement / model.sigma**2
    elif parameter == "sigma":
        derivative = coefficient * (-1.0 / model.sigma
            + displacement**2 / (model.sigma**3 * u))
    elif parameter == "length":
        derivative = wall_ids * (-1.0 / u
            + coefficient * displacement / (model.sigma**2 * u))
    elif parameter == point_parameter:
        derivative = 1.0 / u - coefficient * displacement / (model.sigma**2 * u)
    elif parameter == "delay" and point_parameter == "reset":
        log_density_u = (-0.5 / u + distance**2 / (2.0 * model.sigma**2 * u**2)
                         - model.drift**2 / (2.0 * model.sigma**2))
        derivative = distance / u**2 - coefficient * log_density_u
    else:
        return result
    result[valid] = np.array([1.0, -1.0]) * density * derivative
    return result


def kernel_partial(t, earlier, model, boundary, parameter):
    """Partial of the complete H, including the delayed reset source."""
    u = (t - earlier)[:, None, None]
    wall_ids = np.array([0.0, 1.0])
    walls_t = boundary.value(t) + model.length * wall_ids
    walls_s = boundary.value(earlier)[:, None] + model.length * wall_ids
    difference = walls_t[None, :, None] - walls_s[:, None, :]
    coefficient = difference / u - boundary.velocity(t)
    displacement = difference - model.drift * u
    density = gaussian(displacement, u, model.sigma)
    if parameter == "drift":
        derivative = coefficient * displacement / model.sigma**2
    elif parameter == "sigma":
        derivative = coefficient * (-1.0 / model.sigma
            + displacement**2 / (model.sigma**3 * u))
    elif parameter == "length":
        wall_difference = wall_ids[None, :, None] - wall_ids[None, None, :]
        derivative = wall_difference * (1.0 / u
            - coefficient * displacement / (model.sigma**2 * u))
    else:
        derivative = np.zeros_like(coefficient)
    result = np.array([1.0, -1.0])[None, :, None] * density * derivative
    result[:, :, 0] += source_partial(t, earlier + model.delay, model.reset,
                                     model, boundary, parameter, "reset")
    return result


def solve_physical(model, boundary, step, parameter, retain=False):
    if parameter not in PARAMETERS:
        raise ValueError("Unknown physical parameter")
    count = validate(model, boundary, step)
    times = np.linspace(0.0, model.horizon, count + 1)
    flow, tangent, forcing, omitted_birth = [np.zeros((count + 1, 2)) for _ in range(4)]
    matrix = np.zeros((count + 1, 2, count + 1, 2)) if retain else None
    for i in range(1, count + 1):
        t, earlier = times[i], times[:i]
        g, _ = source(t, 0.0, model.initial, model, boundary)
        dg = source_partial(t, 0.0, model.initial, model, boundary, parameter, "initial")
        h, _ = rows(t, earlier, model, boundary)
        dh = kernel_partial(t, earlier, model, boundary, parameter)
        reset_source, _ = source(t, earlier + model.delay, model.reset, model, boundary)
        weights = np.full(i, step)
        weights[0] *= 0.5
        h *= weights[:, None, None]
        dh *= weights[:, None, None]
        flow[i] = g + np.einsum("sij,sj->i", h, flow[:i])
        forcing[i] = dg + np.einsum("sij,sj->i", dh, flow[:i])
        tangent[i] = forcing[i] + np.einsum("sij,sj->i", h, tangent[:i])
        omitted_kernel = h.copy()
        omitted_kernel[:, :, 0] -= weights[:, None] * reset_source
        omitted_birth[i] = forcing[i] + np.einsum("sij,sj->i", omitted_kernel, omitted_birth[:i])
        if retain:
            matrix[i, :, :i, :] = h.transpose(1, 0, 2)
    return {"time": times, "flow": flow, "tangent": tangent,
            "forcing": forcing, "matrix": matrix, "omitted_birth": omitted_birth}


def perturbed(model, parameter, epsilon):
    return replace(model, **{parameter: getattr(model, parameter) + epsilon})
