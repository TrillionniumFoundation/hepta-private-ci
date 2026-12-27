"""Explicit real-arithmetic derivative and quadrature error majorants."""

import math

import numpy as np


def time_derivative(coefficients, a_constant, d_constant):
    """Keys are twice p in exp(-A/t-Dt) times sum c_p t**(-p)."""
    result = {}
    for twice_p, coefficient in coefficients.items():
        for key, value in ((twice_p + 2, -twice_p * coefficient / 2),
                           (twice_p + 4, a_constant * coefficient),
                           (twice_p, -d_constant * coefficient)):
            result[key] = result.get(key, 0.0) + value
    return result


def kernel_bounds(distance, drift, sigma):
    a_constant = distance ** 2 / (2 * sigma ** 2)
    d_constant = drift ** 2 / (2 * sigma ** 2)
    c_constant = distance * math.exp(-drift * distance / sigma ** 2) / (sigma * math.sqrt(2 * math.pi))
    polynomials = [
        {3: 1.0},
        {3: 1 / distance - drift / sigma ** 2, 5: -distance / sigma ** 2},
        {3: -distance / sigma ** 2, 1: -drift / sigma ** 2},
        {3: -1 / sigma + 2 * drift * distance / sigma ** 3,
         5: distance ** 2 / sigma ** 3, 1: drift ** 2 / sigma ** 3},
    ]
    result = np.zeros((4, 3))
    for row, initial in enumerate(polynomials):
        coefficients = initial
        for order in range(3):
            terms = []
            for twice_p, coefficient in coefficients.items():
                p = twice_p / 2
                supremum = math.exp(p * (math.log(p) - 1 - math.log(a_constant)))
                terms.append(abs(coefficient) * supremum)
            result[row, order] = c_constant * math.fsum(terms)
            coefficients = time_derivative(coefficients, a_constant, d_constant)
    return result


def evaluate(parameters, steps):
    x0, xr, drift, sigma, refractory, horizon = map(float, parameters)
    h = horizon / steps
    depth = math.floor(horizon / refractory)
    reset = kernel_bounds(xr, drift, sigma)
    f = reset[0]
    f_theta = np.vstack((np.zeros(3), reset[1:]))
    m, m_theta = np.zeros(3), np.zeros((4, 3))
    for k in range(depth + 1):
        values = kernel_bounds(x0 + k * xr, drift, sigma)
        m += values[0]
        m_theta += np.vstack((values[1], k * values[1], values[2], values[3]))
    q_bound = 1 + horizon * h * h * f[2] / 12
    resolvent_bound = math.fsum(q_bound ** k for k in range(depth + 1))
    d0 = horizon * (m[2] * f[0] + 2 * m[1] * f[1] + m[0] * f[2]) / 12
    d_theta = horizon * (m_theta[:, 2] * f[0] + 2 * m_theta[:, 1] * f[1]
                         + m_theta[:, 0] * f[2] + m[2] * f_theta[:, 0]
                         + 2 * m[1] * f_theta[:, 1] + m[0] * f_theta[:, 2]) / 12
    flux_error = resolvent_bound * d0 * h * h
    flux_gradient_error = resolvent_bound * (d_theta * h * h
                                             + horizon * f_theta[:, 0] * flux_error)
    return {"kernel_derivative_bounds": f, "flux_derivative_bounds": m,
            "kernel_mixed_derivative_bounds": f_theta, "flux_mixed_derivative_bounds": m_theta,
            "depth": depth, "operator_row_norm_bound": q_bound, "resolvent_bound": resolvent_bound,
            "defect_bound": d0 * h * h, "defect_gradient_bound": d_theta * h * h,
            "flux_error_bound": flux_error,
            "count_error_bound": horizon * flux_error + horizon * h * h * m[2] / 12,
            "flux_gradient_error_bound": flux_gradient_error,
            "count_gradient_error_bound": horizon * flux_gradient_error + horizon * h * h * m_theta[:, 2] / 12}
