"""Analytic C1 contract and contact-pinned Hermite coefficients across torch versions."""

import torch
import contract_table as tab
from abandonment import put_level, HI
from quotes import ETA, GAMMA, Q0, DQ, boundary, fields
from amount_pair import gain


def contract(distance, q, *, clip=False):
    if distance.dtype != torch.float64 or q.dtype != torch.float64:
        raise TypeError("use float64")
    b = boundary(q)
    pb, l, c = put_level(b)
    x = distance.clamp_max(HI) if clip else distance
    # Select the right branch including contact. Never differentiate a clamp at zero.
    pos = torch.where(x >= 0, x, 0.0)
    neg = torch.where(x < 0, x, 0.0)
    E = torch.where(x > 0, fields(q, pos, b)[0] * b, 0.0)
    stop = pb - l * torch.expm1(neg) - c * torch.expm1(ETA * neg)
    P = torch.where(x < 0, stop, pb * torch.exp(-GAMMA * pos))
    return E, P, E - P, b


def physical(u, t):
    q = Q0 - DQ * t
    E, P, _, b = contract(-u / GAMMA, q, clip=True)
    return P / put_level(b)[0] - E / b, gain(b, 8)


def coefficients(mode="analytic"):
    """Keep the frozen interpolation scheme. Set H_u(0,t)=1 for every physical quote."""
    if mode not in ("analytic", "branch", "legacy"):
        raise ValueError("method")
    s = torch.linspace(-1, 1, tab.NODES, dtype=torch.float64)
    u = torch.linspace(tab.START, tab.END, tab.CELLS + 1, dtype=torch.float64)[
        :, None
    ].repeat(1, tab.NODES)
    u.requires_grad_()
    h, m = (physical if mode == "branch" else tab.physical)(u, s)
    grad = torch.autograd.grad(h.sum(), u)[0] / tab.DENSITY
    if mode == "analytic":
        assert (u == 0).sum() == tab.NODES
        grad = torch.where(u == 0, 1 / tab.DENSITY, grad)
    h = h.detach()
    diff = h[1:] - h[:-1]
    proto = torch.stack(
        [
            h[:-1],
            grad[:-1],
            3 * diff - 2 * grad[:-1] - grad[1:],
            grad[:-1] + grad[1:] - 2 * diff,
        ],
        1,
    )
    inv = torch.linalg.inv(s[:, None] ** torch.arange(tab.NODES))
    return (proto @ inv.T).transpose(1, 2).contiguous().float(), (inv @ m).float()


def deployment():
    """Two contact cells are the only intentional change from local old coefficients."""
    old = tab.coefficients()
    legacy = coefficients("legacy")
    if not all(a.equal(b) for a, b in zip(old, legacy, strict=True)):
        raise ArithmeticError("unexpected base")
    new = coefficients()
    patch = old[0].clone()
    k = int(-tab.START * tab.DENSITY)
    patch[k - 1 : k + 1] = new[0][k - 1 : k + 1]
    assert patch.equal(new[0]) and old[1].equal(new[1])
    return dict(legacy=old, analytic=new, two_cells=(patch, old[1]))
