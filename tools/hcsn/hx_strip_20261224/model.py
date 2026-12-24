"""Two layers, causal log-boundary transmission, no hidden cross-layer skip."""

from math import sqrt

import torch
from torch import nn

from strip import Strip

REST, SPAN = 0.24, 0.48
RHO, ZETA, BETA = 0.35, 0.8, 0.22
CALL, PANIC, ADAPT, FEEDBACK = 0.24, 0.55, 1.30, 2.0
SCALE = 0.1


class Fields(nn.Module):
    def __init__(self):
        super().__init__()
        curve = Strip()
        self.register_buffer("ctrl", torch.from_numpy(curve.table()))
        center = torch.tensor(REST, dtype=torch.float64)
        self.register_buffer("center", self(center))
        self.register_buffer("slope", (self(center + 1e-5) - self(center - 1e-5)) / 2e-5)

    def forward(self, margin):
        u = margin.clamp_min(0) * len(self.ctrl)
        index = u.long().clamp_max(len(self.ctrl) - 1)
        t = (u - index).unsqueeze(-1)
        a, b, c, d = self.ctrl[index].unbind(-2)
        # Same Bernstein polynomial as the HIA kernel, evaluated in real arithmetic.
        z = 1 - t
        return z**3 * a + 3 * t * z * (z * b + t * c) + t**3 * d

    def delta(self, margin, mode):
        if mode == "tangent":
            return ((margin - REST).unsqueeze(-1) * self.slope).unbind(-1)
        c, p = (self(margin) - self.center).unbind(-1)
        if mode == "put":
            c = torch.zeros_like(c)
        if mode == "call":
            p = torch.zeros_like(p)
        return c, p


def flow(fields, drive, mode="hx", state=None, feedback=FEEDBACK):
    """Split the three leaky ODEs, keeping the source fixed during each substep."""
    if state is None:
        state = drive.new_zeros((3, drive.shape[0], drive.shape[2]))
    y, b, a = state.unbind()
    rows, margins = [], []
    for d in drive.unbind(1):
        y = RHO * y + (1 - RHO) * (d - feedback * b + a)
        margin = REST + SPAN * torch.tanh(y)
        c, p = fields.delta(margin, mode)
        b = (1 - ZETA) * b + ZETA * (CALL * c + PANIC * p)
        a = (1 - BETA) * a + BETA * ADAPT * p
        rows.append(b / SCALE)
        margins.append(margin)
    return torch.stack(rows, 1), torch.stack((y, b, a)), torch.stack(margins, 1)


def lif(drive):
    """Hard reset by subtraction. Fast sigmoid surrogate for the event only."""
    v = torch.zeros_like(drive[:, 0])
    rows = []
    for d in drive.unbind(1):
        v = 0.7 * v + d
        gap = v - 0.5
        soft = gap / (1 + 2 * gap.abs())
        spike = (gap >= 0).to(v.dtype) + (soft - soft.detach())
        v = v - 0.5 * spike
        rows.append(spike)
    return torch.stack(rows, 1)


class Encoder(nn.Module):
    def __init__(self, features, steps=8, width=24, mode="hx"):
        super().__init__()
        if mode not in ("hx", "tangent", "put", "call", "lif", "tanh"):
            raise ValueError(mode)
        self.fields = (
            Fields().to(dtype=torch.get_default_dtype()) if mode not in ("lif", "tanh") else None
        )
        self.mode = mode
        self.blocks = nn.ModuleList([nn.Linear(features, width), nn.Linear(width, width)])
        for block in self.blocks:
            nn.init.normal_(block.weight, std=0.65 / sqrt(block.in_features))
            nn.init.zeros_(block.bias)
        self.head = nn.Linear(steps * width, 10)

    def layer(self, drive):
        if self.mode == "lif":
            return lif(drive)
        if self.mode == "tanh":
            y = torch.zeros_like(drive[:, 0])
            result = []
            for d in drive.unbind(1):
                y = torch.tanh(0.65 * d + 0.35 * y)
                result.append(y)
            return torch.stack(result, 1)
        return flow(self.fields, drive, self.mode)[0]

    def forward(self, x, clamp=False):
        b = self.layer(self.blocks[0](x))
        z = self.layer(self.blocks[1](torch.zeros_like(b) if clamp else b))
        return self.head(z.flatten(1))


class Attention(nn.Module):
    def __init__(self, features, steps=8, width=12):
        super().__init__()
        self.embed = nn.Linear(features, width)
        self.pos = nn.Parameter(torch.randn(1, steps, width) * 0.1)
        self.block = nn.TransformerEncoderLayer(
            width, 3, dim_feedforward=36, dropout=0.0, activation="gelu", batch_first=True
        )
        self.head = nn.Linear(steps * width, 10)

    def forward(self, x):
        return self.head(self.block(self.embed(x) + self.pos).flatten(1))
