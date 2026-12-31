"""Fixed-grid affine-drift renewal map. CPU float64; no scientific run on import."""

import math

import torch


T = 2.0
REFRACTORY = 0.25
VALID_STEPS = (32, 64, 128, 256)
PARAMETER_ORDER = ("x", "sigma", "a", "b")
BOUNDS = ((0.25, 1.0), (0.5, 1.0), (-0.25, 0.25), (-0.25, 0.25))
INV_SQRT_TWO_PI = 1.0 / math.sqrt(2.0 * math.pi)
OPERATIONS = (
    "evaluate", "gk_build", "reset_build", "torch_exp",
    "torch_solve_triangular",
)


def new_counters():
    """An optional shared dict retains attempts when an evaluation raises."""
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
    for name, value, bounds in zip(PARAMETER_ORDER, (x, sigma, a, b), BOUNDS):
        if not isinstance(value, torch.Tensor):
            raise TypeError(name + " must be a torch.Tensor")
        if value.ndim != 0 or value.layout != torch.strided:
            raise TypeError(name + " must be a strided zero-dimensional tensor")
        if value.device.type != "cpu" or value.dtype != torch.float64:
            raise TypeError(name + " must be CPU float64")
        # Validation alone reads a detached value. All arithmetic below uses
        # the original tensor, including non-leaf tensors supplied by a caller.
        number = float(value.detach().item())
        if not math.isfinite(number):
            raise ValueError(name + " must be finite")
        if not bounds[0] <= number <= bounds[1]:
            raise ValueError(name + " is outside the declared parameter box")


def _build_gk(x, sigma, a, b, N, counters):
    h = T / N
    size = N + 1
    t = torch.arange(size, dtype=torch.float64, device="cpu") * h
    arrival, release = torch.tril_indices(size, size, offset=-1, device="cpu")
    ti, sj = t[arrival], t[release]
    duration = ti - sj
    root_duration = torch.sqrt(duration)
    midpoint_average = (ti + sj) / (2.0 * T)
    y = (x / duration + a + b * midpoint_average) * root_duration / sigma
    phi_y = _counted(counters, "torch_exp", torch.exp, -0.5 * y.square())
    phi_y = phi_y * INV_SQRT_TWO_PI
    g_values = (x / duration - b * duration / (2.0 * T))
    g_values = g_values * phi_y / (sigma * root_duration)

    # f(s,v) is frozen at the left endpoint v=t_k. Only the regular Gaussian
    # factor uses v_mid; the sqrt(t_i-v) factor is integrated over the cell.
    v_mid = sj + h / 2.0
    mid_duration = ti - v_mid
    z = (a + b * (ti + v_mid) / (2.0 * T))
    z = z * torch.sqrt(mid_duration) / sigma
    phi_z = _counted(counters, "torch_exp", torch.exp, -0.5 * z.square())
    phi_z = phi_z * INV_SQRT_TWO_PI

    # Algebraically (2/3)*(duration**1.5-(duration-h)**1.5), without
    # subtracting two nearby powers. Grid geometry is fixed and dyadic.
    right_duration = duration - h
    right_root = torch.sqrt(right_duration)
    weight = (2.0 / 3.0) * h * (
        duration + root_duration * right_root + right_duration
    ) / (root_duration + right_root)
    k_values = b * weight * phi_z / (2.0 * T * sigma)
    zeros = torch.zeros((size, size), dtype=torch.float64, device="cpu")
    G = zeros.index_put((arrival, release), g_values)
    K = zeros.index_put((arrival, release), k_values)
    return t, G, K


def _build_reset(F, N):
    reset_steps = N // 8
    zeros = torch.zeros(
        (N + 1, reset_steps), dtype=torch.float64, device="cpu"
    )
    return torch.cat(((T / N) * F[:, reset_steps:], zeros), dim=1)


def evaluate(x, sigma, a, b, N, *, counters=None):
    """Return one fixed discrete graph; all four original scalar graphs survive.

    F[i,j] approximates the density of arrival at t_i after release at t_j.
    M and F1 use left rectangles; JT is the final grid flow. T/r/N do not
    differentiate. Counters describe Python entries, not internal backward
    kernels or a floating-point operation count.
    """
    counters = new_counters() if counters is None else counters
    counters["evaluate_attempts"] += 1
    _validate(x, sigma, a, b, N)
    t, G, K = _counted(
        counters, "gk_build", _build_gk, x, sigma, a, b, N, counters
    )
    identity = torch.eye(N + 1, dtype=torch.float64, device="cpu")
    F = _counted(
        counters, "torch_solve_triangular", torch.linalg.solve_triangular,
        identity - K, G, upper=False, unitriangular=True,
    )
    A = _counted(counters, "reset_build", _build_reset, F, N)
    J = _counted(
        counters, "torch_solve_triangular", torch.linalg.solve_triangular,
        identity - A, F[:, :1], upper=False, unitriangular=True,
    )[:, 0]
    h = T / N
    result = {
        "t": t, "G": G, "K": K, "F": F, "A": A, "J": J,
        "M": h * J[:-1].sum(),
        "F1": h * F[:-1, 0].sum(),
        "JT": J[-1],
        "N": N, "T": T, "r": REFRACTORY, "h": h,
        "reset_steps": N // 8,
        "parameter_order": PARAMETER_ORDER,
    }
    counters["evaluate_completed"] += 1
    result["counts"] = dict(counters)
    return result
