"""Continuous default boundary. Torch supports both directions and parameter gradients."""

from functools import lru_cache
import math
import numpy as np
import torch

from roll_cell import compact

SIZE = 256
JOIN = math.tanh(3.0)


def chart(z, tail=False):
    """Same core, slower approach to saturation outside +/-3."""
    if not tail:
        return torch.tanh(z)
    a = z.abs()
    edge = 1 - (1 - JOIN) / (1 + (1 + JOIN) * (a - 3).clamp_min(0))
    return torch.where(a <= 3, torch.tanh(z), torch.sign(z) * edge)


def unchart(m, tail=False):
    if not tail:
        return torch.atanh(m)
    a = m.abs()
    d = 3 + ((1 - JOIN) / (1 - a) - 1) / (1 + JOIN)
    return torch.where(a <= JOIN, torch.atanh(m), torch.sign(m) * d)


@lru_cache(None)
def constants():
    tab = compact(SIZE, np.float32)[:, :2].astype(np.float64)
    l, m, r = tab[SIZE // 2 : SIZE // 2 + 3]
    f, h = (l + 6 * m + r) / 8
    return tab, float(f), float(h), float(f / (1 + 2 * f))


def initial(example, burst=False):
    q = constants()[-1]
    zero = torch.zeros_like(example)
    if burst:
        low = zero + 0.0024
        return torch.stack([zero - 0.255, low, low, low])
    return torch.stack([zero, zero + q, zero + q, zero])


def feedback(state, gain, adapt, offset):
    b, _, _, s = state
    return gain * b - adapt * s - offset


def evolve(message, state, tab, f, h, q):
    b, u, v, s = state
    x = SIZE * (0.5 - 0.45 * message)
    i = (x + 0.5).long()
    r = (x - i).unsqueeze(-1)
    m = tab[i + 1]
    val = m + 0.5 * (0.5 - r) ** 2 * (tab[i] - m) + 0.5 * (0.5 + r) ** 2 * (tab[i + 2] - m)
    F, H = val[..., 0], val[..., 1]
    # Centered recursion prevents a one-ulp rest error from seeding the unstable branch.
    da = -(u - q) - (v - q)
    a = (1 - 2 * q) + da
    j = q + a * (F - f) + da * f
    w = a * (H - h) + da * h
    return 0.35 * b + 0.65 * torch.tanh(w), v, j, 0.9 * s + 0.1 * j


def run(sequence, state=None, *, gain=9.0, adapt=0.0, offset=0.0, inverse=False, tail=False):
    """Return messages (or inverse currents), state, then diagnostic (b,J)."""
    if (
        sequence.ndim != 3
        or min(sequence.shape) < 1
        or sequence.dtype not in (torch.float32, torch.float64)
    ):
        raise ValueError("need nonempty batch, time and channel axes")
    if not torch.isfinite(sequence).all() or (inverse and sequence.abs().max() >= 1):
        raise ValueError("nonfinite inputs or saturated message")
    tab, f, h, q = constants()
    tab = torch.as_tensor(tab, device=sequence.device, dtype=sequence.dtype)
    center = tab[SIZE // 2 + 1]
    f, h = (
        center + 0.125 * (tab[SIZE // 2] - center) + 0.125 * (tab[SIZE // 2 + 2] - center)
    ).unbind()
    if state is None:
        state = initial(sequence[:, 0])
    if (
        state.shape != (4, sequence.size(0), sequence.size(2))
        or state.dtype != sequence.dtype
        or state.device != sequence.device
        or not torch.isfinite(state).all()
    ):
        raise ValueError("invalid state")
    if (
        (state[0].abs() > 0.34).any()
        or (state[1:] < 0).any()
        or (state[1:] > 0.25).any()
        or (state[2] > (1 - state[1]) * 0.25).any()
    ):
        raise ValueError("outside the invariant domain")
    out, trace = [], []
    z = state.unbind()
    for item in sequence.unbind(1):
        prior = feedback(z, gain, adapt, offset)
        m = item if inverse else chart(item + prior, tail)
        out.append(unchart(m, tail) - prior if inverse else m)
        z = evolve(m, z, tab, f, h, q)
        trace.append(torch.stack((z[0], z[2]), -1))
    return torch.stack(out, 1), torch.stack(z), torch.stack(trace, 1)


def critical():
    tab, f, h, q = constants()
    df, dh = (tab[SIZE // 2 + 2] - tab[SIZE // 2]) * 2.5 * SIZE
    return float(1 / (-0.09 * (1 - 2 * q) * (dh - 2 * (1 - 2 * q) * h * df)))


def array_step(d, z, gain=9.0, adapt=0.0, offset=0.0, tail=False):
    """FP64 numerical reference for large batches of independent memory cells."""
    tab, f, h, q = constants()
    b, u, v, s = z
    raw = d + gain * b - adapt * s - offset
    m = np.tanh(raw)
    if tail:
        x = np.abs(raw)
        m = np.where(
            x <= 3, m, np.sign(raw) * (1 - (1 - JOIN) / (1 + (1 + JOIN) * np.maximum(x - 3, 0)))
        )
    x = SIZE * (0.5 - 0.45 * m)
    i = (x + 0.5).astype(np.int64)
    r = x - i
    p, t = 0.5 * (0.5 - r) ** 2, 0.5 * (0.5 + r) ** 2

    def column(k):
        a = tab[i + 1, k]
        return a + p * (tab[i, k] - a) + t * (tab[i + 2, k] - a)

    da = -(u - q) - (v - q)
    a = 1 - 2 * q + da
    j = q + a * (column(0) - f) + da * f
    b = 0.35 * b + 0.65 * np.tanh(a * (column(1) - h) + da * h)
    return m, (b, v, j, 0.9 * s + 0.1 * j)
