"""Recover a second contractual state without dividing by a near-zero equity derivative."""

import torch
from quotes import ALPHA, B0, DELTA, DQ, ETA, GAMMA, Q0, R, boundary
from torch.autograd.function import once_differentiable

from abandonment import K, contract, put_level, rate

REF = put_level(B0)[0]


def gain(b, k):
    if k not in [1, 8]:
        raise ValueError("contract gain")
    return 1 + k * (put_level(b)[0] / REF - 1)


def signed(x, q):
    e, p, _, b = contract(x, q, clip=True)
    return p / put_level(b)[0] - e / b


def encode_amount(x, q, k=1):
    h = signed(x, q)
    return torch.stack((rate(h), rate(h * gain(boundary(q), k))), -1)


def raw_coordinates(v, k):
    if v.ndim < 1 or v.size(-1) != 2 or v.dtype != torch.float64:
        raise ValueError("double rate pairs required")
    if k not in [1, 8]:
        raise ValueError("gain")
    if not bool(((v > 0) & (v < 1)).all()):
        raise ValueError("inactive or saturated pair")
    t = torch.sqrt(v / (1 - v))
    pb = REF * (1 + (t[..., 1] / t[..., 0] - 1) / k)
    b = DELTA * (ETA * K / R - (ETA + GAMMA) * pb) / ((ETA - 1) * (DELTA + ALPHA))
    return t[..., 0], b


@torch.no_grad()
def decode(v, k, project=False):
    h, b = raw_coordinates(v, k)
    lo, hi = torch.full_like(b, Q0 - DQ), torch.full_like(b, Q0 + DQ)
    out = (b < boundary(lo) - 1.0e-11) | (b > boundary(hi) + 1.0e-11)
    if not project and bool(out.any()):
        raise ValueError("unattainable price")
    for _ in range(44):
        m = (lo + hi) / 2
        up = boundary(m) < b
        lo, hi = torch.where(up, m, lo), torch.where(up, hi, m)
    q = (lo + hi) / 2
    lo, hi = torch.full_like(b, -12.0), torch.full_like(b, 1.75)
    outside = h > signed(lo, q) + 1.0e-12
    if not project and bool(outside.any()):
        raise ValueError("outside finite distance interval")
    for _ in range(50):
        m = (lo + hi) / 2
        up = signed(m, q) > h
        lo, hi = torch.where(up, m, lo), torch.where(up, hi, m)
    return torch.stack(((lo + hi) / 2, q), -1), out | outside


def jacobian(z, k):
    v = encode_amount(z[..., 0], z[..., 1], k)
    return torch.stack(
        [torch.autograd.grad(y.sum(), z, retain_graph=True)[0] for y in v.unbind(-1)],
        -2,
    )


class Inverse(torch.autograd.Function):
    """First-order only. Use strict inverse; no gradient is invented for projected data."""

    @staticmethod
    def forward(ctx, v, k):
        z, _ = decode(v, k)
        ctx.save_for_backward(z)
        ctx.k = k
        return z

    @staticmethod
    @once_differentiable
    def backward(ctx, dz):
        (z,) = ctx.saved_tensors
        with torch.enable_grad():
            j = jacobian(z.detach().requires_grad_(), ctx.k)
        return torch.linalg.solve(j.transpose(-2, -1), dz.unsqueeze(-1)).squeeze(
            -1
        ), None
