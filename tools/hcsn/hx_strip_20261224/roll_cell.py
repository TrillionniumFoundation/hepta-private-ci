"""A fixed-clock reissue at every sample, with two cohorts of refractory mass."""

import numpy as np
import torch
from killed import Killed

N = 1024
RATE = 5 * N
MODES = ("roll", "noqueue", "linearized", "call", "put")


def table(mode="roll"):
    """Ghost points implement the same C1 polynomial at both extreme distances."""
    if mode not in MODES:
        raise ValueError(mode)
    x = 0.1 + np.arange(-1, N + 2) / RATE
    s, c, p = Killed().moments(0.1, x).T
    f, h = 1 - s, 8 * c + 6 * (p - s)
    if mode == "call":
        h = 8 * c
    if mode == "put":
        h = 6 * (p - s)
    if mode == "linearized":
        i = N // 2 + 1
        # A globally tangent probability becomes negative. Linearize H alone.
        h = h[i] + (h[i + 1] - h[i - 1]) * 0.5 * (np.arange(len(h)) - i)
    return np.stack([f, h, c, p], -1)


def compact(n, dtype, corrected=True):
    """Spacing and dyadic storage are selected independently of execution precision."""
    if n not in (64, 128, 256, 1024):
        raise ValueError("unsupported corrected table")
    t = np.arange(-2, n + 3, dtype=np.float64) / (5 * n) + 0.1
    s, c, p = Killed().moments(0.1, t).T
    y = np.stack([1 - s, 8 * c + 6 * (p - s), c, p], 1)
    data = y[1:-1]
    if corrected:
        data = data - (y[2:] - 2 * data + y[:-2]) / 8
    return data.astype(dtype)


def evaluate(tab, x, deriv=False):
    """Lookup accepts numpy or torch arrays. Internal callers ensure 0.1 <= x <= 0.3."""
    t = (x - 0.2) * RATE + N // 2
    i = (t + 0.5).long() if torch.is_tensor(t) else np.floor(t + 0.5).astype(np.int64)
    r = (t - i)[..., None]
    a, b, c = tab[i], tab[i + 1], tab[i + 2]
    if deriv:
        return RATE * ((0.5 - r) * (b - a) + (0.5 + r) * (c - b))
    return b + (0.5 * (0.5 - r) ** 2) * (a - b) + (0.5 * (0.5 + r) ** 2) * (c - b)


def equilibrium(tab, queue=True):
    f, h = evaluate(tab, np.array(0.2))[:2]
    a = 1 / (1 + 2 * f) if queue else 1.0
    return float(f * a) if queue else 0.0, float(h * a)


def rest(drive, ctrl, queue=True):
    q, _ = equilibrium(ctrl, queue)
    zero = torch.zeros_like(drive[:, 0])
    return torch.stack([zero, zero + q, zero + q])


def run(drive, state=None, mode="roll", trace=False):
    """Torch reference [batch,time,width]. b alone goes to the next layer."""
    q = mode != "noqueue"
    knots = table(mode)
    if state is None:
        state = rest(drive, knots, q)
    _, center = equilibrium(knots, q)
    controls = torch.as_tensor(knots, dtype=drive.dtype, device=drive.device)
    b, u, v = state.unbind()
    rows, observations = [], []
    for d in drive.unbind(1):
        x = 0.2 - 0.085 * d.tanh() - 0.015 * b
        a = 1 - u - v if q else torch.ones_like(b)
        f, h, c, p = evaluate(controls, x).unbind(-1)
        b = 0.35 * b + 0.65 * (a * h - center).tanh()
        j = a * f
        rows.append(b)
        if trace:
            observations.append(torch.stack([x, a, j, a * c, 1 - a * (1 - f - p)], -1))
        if q:
            u, v = v, j
        else:
            u, v = 0 * u, 0 * v
    result = torch.stack(rows, 1), torch.stack([b, u, v])
    return result + (torch.stack(observations, 1),) if trace else result


def invert(path, state=None, *, limit=1.0, repair=False):
    """Reconstruct the currents from b alone. Explicit projections are opt-in."""
    data = np.asarray(path, dtype=np.float64)
    if data.ndim != 3 or data.shape[1] == 0 or not np.isfinite(data).all() or not 0 < limit <= 1:
        raise ValueError("finite B,T,D path and 0 < tanh bound <= 1 required")
    knots = table()
    q, center = equilibrium(knots)
    b, u, v = (
        [np.full_like(data[:, 0], z) for z in (0.0, q, q)] if state is None else np.asarray(state)
    )
    if (
        np.shape([b, u, v]) != (3, *data[:, 0].shape)
        or not np.isfinite([b, u, v]).all()
        or (np.abs(b) > 1).any()
        or np.minimum(u, v).min() < 0
        or np.maximum(u, v).max() > 0.294
    ):
        raise ValueError("inadmissible state")
    edges = 0.2 + (np.arange(N + 2) - 0.5 - N // 2) / RATE
    # A point on a right-hand edge uses the next piece. Form edge values algebraically.
    values = (knots[:-1, 1] + knots[1:, 1]) * 0.5
    drops = 0
    result = np.empty_like(data)
    for idx, now in enumerate(data.swapaxes(0, 1)):
        a = 1 - u - v
        m = 0.2 - 0.015 * b
        lo, hi = m - 0.085 * limit, m + 0.085 * limit
        y = (now - 0.35 * b) / 0.65
        bounds = np.tanh(
            np.stack([evaluate(knots, hi)[..., 1], evaluate(knots, lo)[..., 1]]) * a - center
        )
        invalid = (y < bounds[0]) | (y > bounds[1])
        drops += int(invalid.sum())
        if invalid.any() and not repair:
            raise ValueError("boundary outside conditional range")
        y = np.clip(y, *bounds)
        target = (np.arctanh(y) + center) / a
        i = np.searchsorted(-values, -target, side="right") - 1
        # H = values[i] + slope * z + curvature * z^2, z in [0,1].
        slope = knots[i + 1, 1] - knots[i, 1]
        curvature = 0.5 * (knots[i + 2, 1] - knots[i + 1, 1] - slope)
        delta = values[i] - target
        z = 2 * delta / (-slope + np.sqrt(slope * slope - 4 * curvature * delta))
        x = np.clip(edges[i] + z / RATE, lo, hi)
        signal = np.clip((m - x) / 0.085, -limit, limit)
        if (abs(signal) >= 1).any():
            raise ValueError("saturated, use a physical tanh bound < 1")
        result[:, idx] = np.arctanh(signal)
        b, u, v = (0.35 * b + 0.65 * y if repair else now), v, a * evaluate(knots, x)[..., 0]
    return result, np.stack([b, u, v]), drops
