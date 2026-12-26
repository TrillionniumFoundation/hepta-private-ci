"""FP64 differentiable HCSNQ001 transport with an input-conditioned start.

Uses the first 76 physical parameters of hepta-neuron/src/hcsn_qvi.rs.
The initial map and the controller are extensions, not HCSNQ001 wire fields.
"""

import math
import torch
from torch import nn
import torch.nn.functional as F

LOW, SPAN, DT, H = -0.45, 0.4, 0.0125, 0.05
MU, SIGMA, R, RESET = -0.5, 0.25, 0.5, 0.2
K = (math.sqrt(MU**2 + 2 * R * SIGMA**2) + MU) / SIGMA**2
DELTA = math.exp(-R * 0.1)
SCALE = (2 * K + math.expm1(-2 * K)) / (R * K)
DIFF = SIGMA**2 / (2 * H**2)
KILL = 2 * DIFF


def deposit(b):
    """Cubic deposit in the *new* frame. Support is interior for the allowed b."""
    pos = (RESET - b) / H - 0.5
    i = pos.floor()
    u = pos - i
    weights = torch.stack(
        ((1 - u) ** 3, 3 * u**3 - 6 * u**2 + 4, -3 * u**3 + 3 * u**2 + 3 * u + 1, u**3),
        -1,
    )
    indices = i.long().unsqueeze(-1) + torch.arange(-1, 3, device=b.device)
    return b.new_zeros((*b.shape, 40)).scatter(
        -1, indices, weights / weights.sum(-1, True)
    )


def flat(state):
    return torch.cat([v.flatten(1) for v in state], 1)


def validate(state):
    b, a, w, e = state
    n = len(b)
    if (
        n < 1
        or [tuple(x.shape) for x in state] != [(n, 8), (n, 8, 40), (n, 8, 8), (n, 8)]
        or any(x.dtype != torch.float64 or x.device != b.device for x in state)
    ):
        raise ValueError("incompatible physical state")
    error = (a.sum(2) + w.sum(2) + e - 1).abs().max()
    if (
        not torch.isfinite(flat(state)).all()
        or (b < LOW - 1e-14).any()
        or (b > LOW + SPAN + 1e-14).any()
        or any((x < -2e-14).any() for x in (a, w, e))
        or error > 1e-9
    ):
        raise ValueError("invalid boundary or probability law")
    return float(error.detach())


class QVI(nn.Module):
    def __init__(self, p, adapter):
        super().__init__()
        if (
            p.shape != (76,)
            or adapter.shape != (8, 6)
            or p.dtype != torch.float64
            or adapter.dtype != p.dtype
            or adapter.device != p.device
            or not torch.isfinite(p).all()
            or not torch.isfinite(adapter).all()
        ):
            raise ValueError("invalid QVI parameters")
        self.p = nn.Parameter(p.clone())
        self.adapter = nn.Parameter(adapter.clone())
        center = (torch.arange(40, dtype=p.dtype, device=p.device) + 0.5) * H
        h = torch.exp(-K * center)
        self.register_buffer(
            "call", (K * center + torch.expm1(-K * center)) / (R * K * SCALE)
        )
        self.register_buffer("psi", h * (2 - h))
        age = (torch.arange(8, dtype=p.dtype, device=p.device) + 0.5) * DT
        self.register_buffer("waiting", torch.exp(-R * age))
        self.register_buffer("sign", p.new_tensor([-1.0, 1.0]))

    def begin(self, x):
        b = LOW + SPAN * torch.sigmoid(
            self.p[68:] + F.linear(x, self.adapter[:, :5], self.adapter[:, 5])
        )
        return b, deposit(b), b.new_zeros((*b.shape, 8)), torch.zeros_like(b)

    def advance(self, state, x, steps):
        if (
            type(steps) is not int
            or not 0 <= steps <= 16384
            or x.shape != (len(state[0]), 5)
        ):
            raise ValueError("invalid duration or held control")
        p = self.p
        gains = torch.logaddexp(p[28:44].view(8, 2), p.new_zeros(())) * self.sign
        lower = x @ p[:20].view(4, 5).T
        b, a, w, e = state
        for _ in range(steps):
            hit = torch.exp(-K * (RESET - b))
            psi = hit * (2 - hit)
            amp = (-math.expm1(-R * 0.1)) / (1 - DELTA * psi)
            intervention = (b + SIGMA**2 * K / (2 * R)) / R
            z = K * (RESET - b)
            reset = intervention + (z + torch.expm1(-z)) / (R * K)
            wait = w @ self.waiting
            call = a @ self.call + (wait * reset - w.sum(2) * intervention) / SCALE
            risk = amp * (a @ self.psi + wait * psi)
            normalized = 2 * (b - LOW) / SPAN - 1
            connect = torch.cat((lower, normalized[:, :4] @ p[52:68].view(4, 4).T), 1)
            drive = (
                p[20:28]
                + connect
                + call * gains[:, 0]
                + risk * gains[:, 1]
                + normalized * p[44:52]
            )
            velocity = 1.5 * (LOW + SPAN * torch.sigmoid(drive) - b)
            b = b + DT * velocity
            r = DIFF + (MU - velocity) / (2 * H)
            l = DIFF - (MU - velocity) / (2 * H)
            stay = torch.cat(
                (
                    (1 - DT * (r + KILL)).unsqueeze(2),
                    (1 - DT * (r + l)).unsqueeze(2).expand(-1, -1, 38),
                    (1 - DT * (l + KILL)).unsqueeze(2),
                ),
                2,
            )
            shifted = F.pad(a[:, :, :-1] * r.unsqueeze(2), (1, 0)) + F.pad(
                a[:, :, 1:] * l.unsqueeze(2), (0, 1)
            )
            active = a * stay + DT * shifted + deposit(b) * w[:, :, :1]
            w = torch.cat((w[:, :, 1:], DT * KILL * a[:, :, :1]), 2)
            e = e + DT * KILL * a[:, :, -1]
            a = active
        return b, a, w, e
