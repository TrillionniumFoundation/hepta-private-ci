"""Independent NumPy/SciPy fixed-map evaluation and analytic tangents."""

import math

import numpy as np
from scipy.linalg import solve_triangular


T = 2.0
REFRACTORY = 0.25
VALID_STEPS = (32, 64, 128, 256)
PARAMETER_ORDER = ("x", "sigma", "a", "b")
BOUNDS = ((0.25, 1.0), (0.5, 1.0), (-0.25, 0.25), (-0.25, 0.25))
INV_SQRT_TWO_PI = 1.0 / math.sqrt(2.0 * math.pi)
OPERATIONS = (
    "evaluate", "gk_build", "reset_build", "numpy_exp", "numpy_matmul",
    "scipy_solve_triangular",
)


def new_counters():
    return {name + suffix: 0 for name in OPERATIONS
            for suffix in ("_attempts", "_completed")}


def _counted(counters, name, function, *args, **kwargs):
    counters[name + "_attempts"] += 1
    result = function(*args, **kwargs)
    counters[name + "_completed"] += 1
    return result


def _validate(x, sigma, a, b, N):
    if type(N) is not int:
        raise TypeError("N must be a Python int, not bool")
    if N not in VALID_STEPS:
        raise ValueError("N must be one of 32, 64, 128, 256")
    values = []
    for name, value, bounds in zip(PARAMETER_ORDER, (x, sigma, a, b), BOUNDS):
        if type(value) not in (float, np.float64):
            raise TypeError(name + " must be a Python float or numpy.float64")
        number = float(value)
        if not math.isfinite(number):
            raise ValueError(name + " must be finite")
        if not bounds[0] <= number <= bounds[1]:
            raise ValueError(name + " is outside the declared parameter box")
        values.append(number)
    return tuple(values)


def _build_gk(x, sigma, a, b, N, counters):
    h = T / N
    size = N + 1
    t = np.arange(size, dtype=np.float64) * h
    row, col = np.tril_indices(size, k=-1)
    arrival, release = t[row], t[col]
    u = arrival - release
    sqrt_u = np.sqrt(u)
    q = (arrival + release) / (2.0 * T)
    y = (x / u + a + b * q) * sqrt_u / sigma
    phi_y = _counted(counters, "numpy_exp", np.exp, -0.5 * y * y)
    phi_y *= INV_SQRT_TWO_PI
    p = phi_y / (sigma * sqrt_u)
    source_factor = x / u - b * u / (2.0 * T)
    g = source_factor * p
    G = np.zeros((size, size), dtype=np.float64)
    G[row, col] = g
    dG = np.zeros((4, size, size), dtype=np.float64)
    dG[0, row, col] = p * (
        1.0 / u - source_factor * y / (sigma * sqrt_u)
    )
    dG[1, row, col] = g * (y * y - 1.0) / sigma
    dG[2, row, col] = -g * y * sqrt_u / sigma
    dG[3, row, col] = p * (
        -u / (2.0 * T) - source_factor * y * q * sqrt_u / sigma
    )

    v_mid = release + h / 2.0
    u_mid = arrival - v_mid
    sqrt_mid = np.sqrt(u_mid)
    q_mid = (arrival + v_mid) / (2.0 * T)
    z = (a + b * q_mid) * sqrt_mid / sigma
    phi_z = _counted(counters, "numpy_exp", np.exp, -0.5 * z * z)
    phi_z *= INV_SQRT_TWO_PI
    # Same exact product-integration weight, evaluated independently using
    # direct powers rather than the cancellation-avoiding Torch expression.
    weight = (2.0 / 3.0) * (u ** 1.5 - (u - h) ** 1.5)
    base = weight * phi_z / (2.0 * T * sigma)
    k = b * base
    K = np.zeros((size, size), dtype=np.float64)
    K[row, col] = k
    dK = np.zeros((4, size, size), dtype=np.float64)
    dK[1, row, col] = k * (z * z - 1.0) / sigma
    dK[2, row, col] = -k * z * sqrt_mid / sigma
    # Keep the derivative at b=0; no division by b.
    dK[3, row, col] = base * (
        1.0 - b * z * q_mid * sqrt_mid / sigma
    )
    return t, G, K, dG, dK


def _build_reset(F, dF, N):
    h = T / N
    reset_steps = N // 8
    size = N + 1
    A = np.concatenate(
        (h * F[:, reset_steps:], np.zeros((size, reset_steps))), axis=1
    )
    dA = np.concatenate(
        (h * dF[:, :, reset_steps:], np.zeros((4, size, reset_steps))),
        axis=2,
    )
    return A, dA


def evaluate(x, sigma, a, b, N, *, counters=None):
    """Return analytic tangents in parameter order (x, sigma, a, b).

    No automatic differentiation, finite differences, or import of the Torch
    operator is used. Float64 evaluation is not an interval enclosure.
    """
    counters = new_counters() if counters is None else counters
    counters["evaluate_attempts"] += 1
    x, sigma, a, b = _validate(x, sigma, a, b, N)
    t, G, K, dG, dK = _counted(
        counters, "gk_build", _build_gk, x, sigma, a, b, N, counters
    )
    identity = np.eye(N + 1, dtype=np.float64)
    L = identity - K
    F = _counted(
        counters, "scipy_solve_triangular", solve_triangular,
        L, G, lower=True, unit_diagonal=True, check_finite=False,
    )
    tangent_rhs = [
        dG[j] + _counted(counters, "numpy_matmul", np.matmul, dK[j], F)
        for j in range(4)
    ]
    flat_dF = _counted(
        counters, "scipy_solve_triangular", solve_triangular,
        L, np.concatenate(tangent_rhs, axis=1),
        lower=True, unit_diagonal=True, check_finite=False,
    )
    dF = np.stack(np.split(flat_dF, 4, axis=1), axis=0)
    A, dA = _counted(counters, "reset_build", _build_reset, F, dF, N)
    renewal_L = identity - A
    J = _counted(
        counters, "scipy_solve_triangular", solve_triangular,
        renewal_L, F[:, 0],
        lower=True, unit_diagonal=True, check_finite=False,
    )
    renewal_rhs = [
        dF[j, :, 0] + _counted(
            counters, "numpy_matmul", np.matmul, dA[j], J
        )
        for j in range(4)
    ]
    dJ = _counted(
        counters, "scipy_solve_triangular", solve_triangular,
        renewal_L, np.stack(renewal_rhs, axis=1),
        lower=True, unit_diagonal=True, check_finite=False,
    ).T
    h = T / N
    result = {
        "t": t, "G": G, "K": K, "F": F, "A": A, "J": J,
        "M": float(h * np.sum(J[:-1])),
        "F1": float(h * np.sum(F[:-1, 0])),
        "JT": float(J[-1]),
        "dG": dG, "dK": dK, "dF": dF, "dA": dA, "dJ": dJ,
        "dM": h * np.sum(dJ[:, :-1], axis=1),
        "dF1": h * np.sum(dF[:, :-1, 0], axis=1),
        "dJT": dJ[:, -1],
        "N": N, "T": T, "r": REFRACTORY, "h": h,
        "reset_steps": N // 8, "parameter_order": PARAMETER_ORDER,
    }
    counters["evaluate_completed"] += 1
    result["counts"] = dict(counters)
    return result
