"""Shared pressure samples: the same pair at a knot is used by both neighbors."""

import torch
from contact_contract import physical
from contract_table import START, END, DENSITY, CELLS
from abandonment import rate


def nodes():
    with torch.enable_grad():
        u = torch.linspace(
            START, END, CELLS + 1, dtype=torch.float64, requires_grad=True
        )
        h = physical(u, torch.zeros_like(u))[0]
        slope = torch.autograd.grad(h.sum(), u)[0] / DENSITY
    cut = int(-START * DENSITY)
    assert h[cut].item() == 1.0 and abs(float(slope[cut]) - 1 / DENSITY) < 1e-12
    slope[cut] = 1 / DENSITY
    # Constant extension on both sides of the interpolated domain.
    slope[0] = slope[-1] = 0.0
    return torch.stack((h.detach(), slope), -1)


def expanded(t, a, b):
    f, df = a.unbind(-1)
    g, dg = b.unbind(-1)
    s = 1 - t
    return s.square() * ((1 + 2 * t) * f + t * df) + t.square() * (
        (1 + 2 * s) * g - s * dg
    )


def eval_pair(t, a, b):
    f, df = a.unbind(-1)
    g, dg = b.unbind(-1)
    s = 1 - t
    q = torch.where(t <= 0.5, t.square() * (3 - 2 * t), 1 - s.square() * (3 - 2 * s))
    return (1 - q) * f + q * g + (t * s) * (s * df - t * dg)


def joined(u, data):
    x = (u - START).clamp(0.0, END - START) * DENSITY
    i = x.long().clamp_max(CELLS - 1)
    return rate(eval_pair(x - i, data[i], data[i + 1]))
