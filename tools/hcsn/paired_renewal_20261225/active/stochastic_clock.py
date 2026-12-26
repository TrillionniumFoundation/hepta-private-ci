"""Real repeated hits of an integrate-and-fire diffusion on a contract-dependent clock."""

import math
import torch
from quotes import Q0, DQ, boundary
from abandonment import velocity, quotes_to_coordinates

MU = 0.8
SIGMA = 0.45
PERIOD = 0.35
WARM = 0.1


def mean_max(s):
    z = MU * s.sqrt() / SIGMA
    density = torch.exp(-0.5 * z.square()) / math.sqrt(2 * math.pi)
    cdf = 0.5 * torch.erfc(-z / math.sqrt(2))
    return (
        MU * s * cdf + SIGMA * s.sqrt() * density + SIGMA**2 / (2 * MU) * (2 * cdf - 1)
    )


def speed(s):
    z = MU * s.sqrt() / SIGMA
    return MU * 0.5 * torch.erfc(-z / math.sqrt(2)) + SIGMA * torch.exp(
        -0.5 * z.square()
    ) / torch.sqrt(2 * math.pi * s)


def curvature(s):
    return (
        -SIGMA
        * torch.exp(-0.5 * (MU / SIGMA) ** 2 * s)
        / (2 * math.sqrt(2 * math.pi) * s**1.5)
    )


def scale():
    s = torch.tensor(WARM, dtype=torch.float64)
    return float((mean_max(s + 1) - mean_max(s)) / PERIOD)


K = scale()


def prepare(h, state=None):
    if (
        h.dtype != torch.float64
        or h.ndim == 0
        or h.shape[-1] == 0
        or not ((h >= 0) & (h <= 1)).all()
    ):
        raise ValueError("expected a nonempty clock in [0,1]")
    if state is None:
        state = h.new_zeros((*h.shape[:-1], 2))
    if (
        state.shape != (*h.shape[:-1], 2)
        or state.dtype != h.dtype
        or not ((state >= 0) & (state <= 1)).all()
    ):
        raise ValueError("history")
    merged = torch.cat([state, h], -1)
    return merged[..., 1:-1], merged[..., :-2], merged[..., -2:]


def transient(h, last, earlier):
    s = torch.stack([torch.zeros_like(last), last, last + earlier], -1) + WARM
    return (mean_max(s + h[..., None]) - mean_max(s)).mean(-1) / PERIOD


def counts(h, state=None):
    last, earlier, cache = prepare(h, state)
    c = transient(h, last, earlier)
    d = h * (MU / PERIOD)
    return torch.stack([d, c], -1), cache


def mix(dc):
    d, c = dc.unbind(-1)
    return torch.stack([0.75 * d + 0.25 * c, 0.25 * d + 0.75 * c], -1)


def encode(h, state=None):
    dc, state = counts(h, state)
    return boundary(Q0 + DQ * (2 * mix(dc) / K - 1)), state


def neuron(u, q, state=None):
    if not ((q >= Q0 - DQ) & (q <= Q0 + DQ)).all():
        raise ValueError("funding rate")
    return encode(velocity(u, q), state)


def decode(prices, *, grad=False):
    if grad:
        from quote_inverse import invert_quotes

        p = invert_quotes(prices)
    else:
        p = quotes_to_coordinates(prices)
    a, b = ((p + 1) * (K / 2)).unbind(-1)
    stationary = 1.5 * a - 0.5 * b
    transient_count = 1.5 * b - 0.5 * a
    return stationary * (PERIOD / MU), transient_count


def jacobian_bands(h, state=None):
    last, earlier, _ = prepare(h, state)
    s = torch.stack([torch.zeros_like(last), last, last + earlier], -1) + WARM
    end = speed(s + h[..., None])
    diff = end - speed(s)
    return torch.stack([end.sum(-1), diff[..., 1:].sum(-1), diff[..., 2]], -1) / (
        3 * PERIOD
    )


@torch.no_grad()
def decode_one(c):
    """Projected scalar Newton inverse of a pure transient count with zero history."""
    last = torch.zeros_like(c[..., 0])
    earlier = last
    result = []
    for v in c.unbind(-1):
        s = torch.stack([torch.zeros_like(last), last, last + earlier], -1) + WARM
        initial = mean_max(s)
        h = (v * PERIOD / MU).clamp(0, 1)
        for _ in range(7):
            end = s + h[..., None]
            err = (mean_max(end) - initial).mean(-1) - v * PERIOD
            h = (h - err / speed(end).mean(-1)).clamp(0, 1)
        result.append(h)
        earlier, last = last, h
    return torch.stack(result, -1)
