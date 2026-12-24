"""Fixed-size cohort filter. The only wire is the next log-boundary increment."""

from functools import lru_cache
from typing import NamedTuple
import numpy as np
import torch
from torch import nn
from nominal import Nominal

TICKS = 8
TS, XS = 800, 1000
MINU, MINX = 38, 98
UNIT = 1 << 32
RATES = (-0.02, 0.02)
PERSIST = (0.0, 0.1, 0.2, 0.25, 0.5, 0.8, 1.0)
METHODS = ("dual", "call", "put", "flux", "constant")


@lru_cache(2)
def grid(growth):
    if growth not in RATES:
        raise ValueError("tested growth is -0.02 or +0.02")
    op = Nominal(growth)
    u = np.arange(MINU, 962 + 1) / TS
    x = np.arange(MINX, 302 + 1) / XS
    raw = np.concatenate([op.moments(v[:, None], x) for v in np.array_split(u, 16)])
    bank = np.rint(raw * UNIT).astype(np.int64)
    if not (
        np.all(bank >= 0)
        and (bank[..., 0] <= UNIT).all()
        and np.all(np.diff(bank[..., 0], axis=0) <= 0)
    ):
        raise ArithmeticError("invalid survival grid")
    return bank


class State(NamedTuple):
    pressure: torch.Tensor
    age: torch.Tensor
    position: torch.Tensor
    original: torch.Tensor
    alive: torch.Tensor
    queue: torch.Tensor


def initial(x):
    z = torch.zeros_like(x)
    y = z.unsqueeze(-1)
    a = y.expand(*x.shape, TICKS)
    # Preload a unit mass due now. The first fresh mass is exactly one.
    return State(z, a, a + 0.2, a, a + 1, torch.stack((z + 1, z, z), -1))


def axis(t, units, start):
    scaled = t * units
    center = torch.floor(scaled + 0.5)
    d = scaled - center
    weights = torch.stack((0.5 * (0.5 - d) ** 2, 0.75 - d * d, 0.5 * (0.5 + d) ** 2), -1)
    return center.long()[..., None] - start + torch.arange(-1, 2, device=t.device), weights


class Flow(nn.Module):
    def __init__(self, growth=0.02, retain=0.2, mode="dual"):
        super().__init__()
        if mode not in METHODS or not 0 <= retain <= 1 or growth not in RATES:
            raise ValueError("configuration")
        self.growth = float(growth)
        self.retain = float(retain)
        self.mode = mode
        self.op = Nominal(growth)
        self.register_buffer(
            "table", torch.from_numpy(grid(growth)).double() / UNIT, persistent=False
        )
        s, c, p = self.op.moments(0.1, 0.2)
        self.center = float(
            {
                "dual": 8 * c + 6 * (p - s),
                "call": 8 * c,
                "put": 6 * (p - s),
                "flux": 1 - s,
                "constant": 0,
            }[mode]
        )

    def field(self, age, x):
        i, a = axis(age, TS, MINU)
        j, b = axis(x, XS, MINX)
        v = i[..., None] * self.table.shape[1] + j.unsqueeze(-2)
        mass = a[..., None] * b.unsqueeze(-2)
        return (self.table.view(-1, 3)[v] * mass.unsqueeze(-1)).sum((-3, -2))

    def prepare(self, state):
        b, u, x, w, s, q = state
        z = b[..., None]
        one = torch.ones_like(z)
        r = self.retain
        new = 1 - r + r * (q[..., 0] + w[..., -1] * s[..., -1])
        ages = torch.cat((one * 0, u[..., :-1]), -1) + 0.1 * (1 + 0.5 * z)
        mass = torch.cat((new[..., None], r * w[..., :-1]), -1)
        prev = torch.cat((one, s[..., :-1]), -1)
        return ages, mass, prev, r * q[..., 1:]

    def step(self, state, d, direct=False):
        b = state.pressure
        age, w, s, q = self.prepare(state)
        x = 0.2 - 0.085 * d.tanh() - 0.015 * b
        a = torch.cat((x.unsqueeze(-1), state.position[..., :-1]), -1)
        if direct:
            z = torch.from_numpy(self.op.moments(age.numpy(), a.numpy()))
        else:
            z = self.field(age, a)
        live = z[..., 0]
        hit = (w * (s - live)).sum(-1)
        active = (w * live).sum(-1)
        call = (w * z[..., 1]).sum(-1)
        put = (w * (z[..., 2] - live)).sum(-1)
        if self.mode == "dual":
            score = 8 * call + 6 * put
        elif self.mode == "call":
            score = 8 * call
        elif self.mode == "put":
            score = 6 * put
        elif self.mode == "flux":
            score = hit
        else:
            score = hit * 0 + self.center
        b1 = 0.35 * b + 0.65 * (score - self.center).tanh()
        queue = torch.cat((q, hit.unsqueeze(-1)), -1)
        data = torch.stack([hit, active, queue.sum(-1), call, put + 1, w[..., 0], score], -1)
        return State(b1, age, a, w, live, queue), data

    def transmit(self, b):
        return (0.1 * self.growth) * (1 + 0.5 * b)

    def receive(self, delta):
        return (delta / (0.1 * self.growth) - 1) * 2

    def forward(self, drive, state=None, *, direct=False):
        if drive.ndim < 2 or drive.shape[1] < 1 or not torch.isfinite(drive).all():
            raise ValueError("finite batch x time x ... inputs required")
        if state is None:
            state = initial(drive[:, 0])
        trace = []
        out = []
        for d in drive.unbind(1):
            state, data = self.step(state, d, direct)
            trace.append(data)
            out.append(self.transmit(state.pressure))
        return torch.stack(out, 1), state, torch.stack(trace, 1)

    def inverse_h(self, u, h):
        """Choose the quadratic by knot values, use a rationalized root."""
        i, t = axis(u, TS, MINU)
        z = (self.table[i] * t[..., None, None]).sum(-3)
        c = 8 * z[..., 1] + 6 * (z[..., 2] - z[..., 0])
        knots = (c[..., 1:] + c[..., :-1]) * 0.5
        k = (knots > h[..., None]).sum(-1).clamp(1, c.shape[-1] - 2)
        idx = k[..., None] + torch.arange(-1, 2, device=h.device)
        l, m, r = torch.gather(c, -1, idx).unbind(-1)
        gap = 0.5 * (l + m) - h
        slope = l - m
        quad = 0.5 * (2 * m - r - l)
        y = 2 * gap / (slope + torch.sqrt((slope**2 + 4 * quad * gap).clamp_min(0)))
        return (k.to(u.dtype) + MINX - 0.5 + y) / XS

    def decode(self, wire, state=None, *, project=False):
        if (
            self.mode != "dual"
            or self.retain == 1
            or wire.ndim < 2
            or wire.shape[1] < 1
            or not torch.isfinite(wire).all()
        ):
            raise ValueError("expected dual wire with nonzero renewal")
        if state is None:
            state = initial(wire[:, 0])
        out = []
        for target in self.receive(wire).unbind(1):
            b = state.pressure
            u, w, _, _ = self.prepare(state)
            prior = self.field(u[..., 1:], state.position[..., :-1])
            y = (target - 0.35 * b) / 0.65
            if not project and torch.any(abs(y) >= 1):
                raise ValueError("unreachable update")
            if project:
                y = y.clamp(-0.999999, 0.999999)
            v = 8 * prior[..., 1] + 6 * (prior[..., 2] - prior[..., 0])
            h = (torch.atanh(y) + self.center - (v * w[..., 1:]).sum(-1)) / w[..., 0]
            x = self.inverse_h(u[..., 0], h)
            t = (0.2 - 0.015 * b - x) / 0.085
            if not project and (not torch.isfinite(t).all() or torch.any(abs(t) >= 1)):
                raise ValueError("unreachable drive")
            d = torch.atanh(t.clamp(-0.999999, 0.999999) if project else t)
            state, _ = self.step(state, d)
            out.append(d)
        return torch.stack(out, 1), state
