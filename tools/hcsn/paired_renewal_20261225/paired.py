"""Stationary-contract prices, integrated phase flux and log-boundary-only layers."""

import json
import math
from pathlib import Path

import torch
from torch import nn

# The standalone accelerator wrapper substitutes the pinned table on this line.
CURVE = json.loads(Path(__file__).with_name("curve.json").read_text())
CENTER, SCALE = 0.121, 0.086
RHO, LEAK = 0.85, 0.5


def prices(x, table):
    """Interpolated A and P. The upper cap is beyond the silent contact."""
    q = x.clamp(0, 0.3) * CURVE["per_unit"]
    i = q.long().clamp(max=len(CURVE["pieces"]) - 1)
    t = q - i
    a, b, c, d, e, f, g, h = table[i].unbind(-1)
    return a + t * (b + t * (c + t * d)), e + t * (f + t * (g + t * h))


def speed(u, table, mode="hx"):
    if mode == "sigmoid":
        return torch.sigmoid(2 * u)
    if mode not in ("hx", "flat"):
        raise ValueError(mode)
    a, p = prices(CENTER - SCALE * u, table.to(dtype=u.dtype))
    return (p - a).relu().square()


def kernel(length, ref):
    """Lower triangular exponential convolution for a block."""
    t = torch.arange(length, device=ref.device)
    lag = t[:, None] - t[None, :]
    return (1 - LEAK) * torch.exp2(-lag.clamp_min(0).to(ref.dtype)).tril()


def propagate(v, state=None, rho=RHO, filt=None):
    """[batch, time, width] -> centered log boundaries, (phase, previous wire)."""
    if v.ndim != 3 or v.size(1) == 0:
        raise ValueError("nonempty three-dimensional speeds required")
    if state is None:
        start = v[:, 0] * 0
        old = torch.cat((start, start), -1)
    else:
        start, old = state
        if start.shape != v[:, 0].shape or old.shape != (len(v), 2 * v.size(2)):
            raise ValueError("state shape")
    # Limit time in a prefix sum, including for long streaming training.
    if v.size(1) > 128:
        parts = []
        for chunk in v.split(128, dim=1):
            y, state = propagate(chunk, state, rho)
            parts.append(y)
        return torch.cat(parts, 1), state
    end = v.cumsum(1) + start.unsqueeze(1)
    mid = end - 0.5 * v
    sine = torch.sin(math.pi * torch.minimum(v, 1 - v))
    ac = (rho / math.pi) * sine * torch.cos((2 * math.pi) * mid)
    impulse = 2 * torch.cat((v + ac, v - ac), -1) - 1
    if filt is None:
        filt = kernel(v.size(1), v)
    # Seed the convolution by z[-1]. LEAK = 1/2 so the first column is the decay.
    wire = filt @ impulse + filt[:, :1] * old.unsqueeze(1)
    return wire, (end[:, -1].remainder(1.0), wire[:, -1])


def decode(wire, previous=None):
    """Recover the phase speed without estimating or unwrapping the phase."""
    if wire.ndim != 3 or wire.size(2) % 2 or not wire.size(1):
        raise ValueError("paired channels required")
    if previous is None:
        previous = torch.zeros_like(wire[:, 0])
    if previous.shape != wire[:, 0].shape:
        raise ValueError("previous wire shape")
    prev = torch.cat((previous.unsqueeze(1), wire[:, :-1]), dim=1)
    plus, minus = ((wire - LEAK * prev) / (1 - LEAK)).chunk(2, -1)
    return 0.5 + 0.25 * (plus + minus)


def invert_speed(target, table, mode="hx", iterations=48):
    """On the open firing branch. Saturated targets have no unique inverse."""
    if not ((target > 0) & (target < 1)).all():
        raise ValueError("interior target required")
    if mode == "sigmoid":
        return torch.logit(target) / 2
    low = torch.full_like(target, (CENTER - 0.3) / SCALE)
    high = torch.full_like(target, CENTER / SCALE)
    for _ in range(iterations):
        mid = 0.5 * (low + high)
        lower = speed(mid, table, mode) < target
        low, high = torch.where(lower, mid, low), torch.where(lower, high, mid)
    return 0.5 * (low + high)


class PairedEncoder(nn.Module):
    def __init__(self, dim=12, width=24, classes=6, mode="hx"):
        super().__init__()
        self.mode = mode
        self.register_buffer(
            "table", torch.tensor(CURVE["pieces"], dtype=torch.float64)
        )
        self.body = nn.ModuleList([nn.Linear(dim, width), nn.Linear(2 * width, width)])
        self.head = nn.Linear(2 * width, classes)

    def layer(self, layer, x, state=None, filt=None):
        v = speed(layer(x), self.table, self.mode)
        return propagate(v, state, 0.0 if self.mode == "flat" else RHO, filt)

    def stream(self, x, states=(None, None)):
        if len(states) != len(self.body):
            raise ValueError("one state per layer")
        out = []
        op = kernel(x.size(1), x) if x.size(1) <= 128 else None
        for layer, state in zip(self.body, states):
            x, new = self.layer(layer, x, state, op)
            out.append(new)
        return x, tuple(out)

    def forward(self, x):
        wire, _ = self.stream(x)
        return self.head(wire.mean(1))
