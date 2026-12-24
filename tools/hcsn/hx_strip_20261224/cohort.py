"""Boundary-only, causally coupled first-passage populations with wall-time refractory queues."""

from functools import lru_cache
from typing import NamedTuple

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from killed import Killed

MAX_TIME = 3.0
LO, HI = 0.05, 0.35
RESET = 0.20
CAP = 0.135
H = 0.2
DT = 0.1
RHO = 0.35


@lru_cache(2)
def lookup(nt=768, nx=192):
    op = Killed()
    u = np.linspace(0, MAX_TIME, nt + 1)[:, None]
    x = np.linspace(LO, HI, nx + 1)[None, :]
    values = op.moments(u, x)
    if (
        not np.isfinite(values).all()
        or np.any(values < -1e-12)
        or np.any(values[1:, :, 0] > values[:-1, :, 0])
    ):
        raise ArithmeticError("invalid population field")
    return torch.tensor(values.transpose(2, 0, 1).copy()).unsqueeze(0)


class Table(nn.Module):
    # Preserve graph construction order when replaying the first actor experiment.
    # Both branches use identical arithmetic in the forward pass.
    moments_first = False

    def __init__(self, nt=768, nx=192):
        super().__init__()
        self.register_buffer("bank", lookup(nt, nx).clone())
        self.register_buffer("rest", torch.from_numpy(Killed().moments(0.0, RESET)[1:]))

    def forward(self, t, x):
        # All calls are bounded structurally: .065 <= x <= .335 and t <= 1.7 * horizon.
        pos = torch.stack([(2 * x - (HI + LO)) / (HI - LO), 2 * t / MAX_TIME - 1], -1)
        out = F.grid_sample(
            self.bank,
            pos.reshape(1, 1, -1, 2),
            mode="bilinear",
            padding_mode="border",
            align_corners=True,
        )
        return out[0, :, 0].T.reshape(*x.shape, 3)


class SmoothTable(Table):
    """Positive tensor-product quadratic B-spline approximant in clock and distance."""

    @staticmethod
    def axis(v, size):
        k = torch.floor(v + 0.5)
        a = v - k
        basis = torch.stack([0.5 * (0.5 - a) ** 2, 0.75 - a * a, 0.5 * (0.5 + a) ** 2], -1)
        idx = k.long()[..., None] + torch.arange(-1, 2, device=v.device)
        return idx.clamp(0, size - 1), basis

    def forward(self, t, x):
        nt, nx = self.bank.shape[-2:]
        i, p = self.axis(t * ((nt - 1) / MAX_TIME), nt)
        j, q = self.axis((x - LO) * ((nx - 1) / (HI - LO)), nx)
        ids = i[..., None] * nx + j[..., None, :]
        coeff = p[..., None] * q[..., None, :]
        samples = self.bank[0].flatten(1).T[ids]
        return (coeff[..., None] * samples).sum((-3, -2))


class Direct:
    """Evaluate analytic fields without interpolation for independent reference runs."""

    def __init__(self):
        self.op = Killed()
        self.rest = torch.from_numpy(self.op.moments(0.0, RESET)[1:])

    def __call__(self, t, x):
        return torch.from_numpy(self.op.moments(t.numpy(), x.numpy()))


class State(NamedTuple):
    boundary: torch.Tensor
    age: torch.Tensor
    distance: torch.Tensor
    weight: torch.Tensor
    survival: torch.Tensor
    queue: torch.Tensor
    steps: int


def start(template, delay):
    z = torch.zeros_like(template)
    a = z.unsqueeze(-1)
    return State(z, a, a + RESET, a + 1, a + 1, a.expand(*z.shape, delay), 0)


def evolve(fields, drive, mode="dual", state=None, *, dt=DT, delay=2, diagnose=False, ledger=None):
    if mode not in ("dual", "put", "call", "absorbed", "open", "reset_only", "fresh", "constant"):
        raise ValueError(mode)
    if not dt > 0 or delay < 1 or not drive.shape[1]:
        raise ValueError("empty sequence or invalid time mesh")
    if state is None:
        state = start(drive[:, 0], delay)
    if state.queue.shape[-1] != delay or (state.steps + drive.shape[1]) * dt * 1.7 > MAX_TIME:
        raise ValueError("delay changed or qualified horizon exceeded")
    rows = []
    traces = []
    decay = RHO ** (dt / DT)
    for d in drive.unbind(1):
        if mode == "fresh":
            state = start(d, delay)
        b, age, a, w, prev, q, step = state
        clock = dt * (1 + 0.7 * torch.tanh(d + (0.0 if mode == "open" else 4 * b)))
        age = age + clock[..., None]
        values = fields(age, a)
        surv = values[..., 0]
        early = getattr(fields, "moments_first", False)
        if early:
            totals = (w.unsqueeze(-1) * values).sum(-2)
        if ledger is None:
            j = (w * (prev - surv)).sum(-1)
        else:
            active, j = ledger(w, prev, surv)
        if not early:
            totals = (w.unsqueeze(-1) * values).sum(-2)
        if ledger is None:
            active = totals[..., 0]
        refractory = q.sum(-1) + j
        if ledger is not None and not torch.all(active + refractory == 1):
            raise ArithmeticError("integer ledger out of balance")
        c = totals[..., 1] - fields.rest[0]
        p = totals[..., 2] + refractory - fields.rest[1]
        target = 8 * c + 6 * p
        if mode == "put":
            target = 6 * p
        if mode == "call":
            target = 8 * c
        if mode == "reset_only":
            target = 2 * refractory
        if mode == "constant":
            target = target * 0.0
        b = decay * b + (1 - decay) * CAP * torch.tanh(target)
        if mode == "absorbed":
            # Pack all inactive mass into the last slot without releasing it again.
            release = torch.zeros_like(b)
            q = torch.cat((torch.zeros_like(q[..., 1:]), refractory[..., None]), -1)
        else:
            release = q[..., 0]
            q = torch.cat((q[..., 1:], j.unsqueeze(-1)), -1)
        if diagnose:
            traces.append(torch.stack([active, refractory, j, release, c, p, clock, b], -1))
        dist = RESET - (b * 0.0 if mode == "open" else b)
        z = torch.zeros_like(release).unsqueeze(-1)
        state = State(
            b,
            torch.cat((age, z), -1),
            torch.cat((a, dist[..., None]), -1),
            torch.cat((w, release[..., None]), -1),
            torch.cat((surv, z + 1), -1),
            q,
            step + 1,
        )
        rows.append(b)
    return torch.stack(rows, 1), state, torch.stack(traces, 1) if diagnose else None


class Transport(nn.Module):
    """One operator for either layer. Scale and center use a deterministic zero drive."""

    def __init__(self, mode, steps=8):
        super().__init__()
        self.mode = mode
        self.fields = Table()
        with torch.no_grad():
            probe = (
                torch.tensor([-1.0, 0.0, 1.0], dtype=torch.float64)
                .view(-1, 1, 1)
                .expand(3, steps, 1)
            )
            b, _, _ = evolve(self.fields, probe, mode)
            center = b[1:2].clone()
            scale = ((b - center).square().mean()).sqrt().clamp_min(0.001)
        self.register_buffer("center", center)
        self.register_buffer("scale", scale)

    def forward(self, drive):
        b, _, _ = evolve(self.fields, drive, self.mode)
        return (b - self.center) / self.scale
