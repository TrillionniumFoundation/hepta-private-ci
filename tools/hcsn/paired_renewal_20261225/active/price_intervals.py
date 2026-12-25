"""Outer intervals for rounded prices. Real-arithmetic derivation and finite-precision padding."""

import torch
from quotes import ALPHA, DELTA, DQ, ETA, GAMMA, Q0, R, boundary

from abandonment import RHO, K, flux, put_level, rate
from amount_pair import REF, gain, signed

PAD = 2.0e-11
XMIN, XMAX = -12.0, 1.75


def constants(z):
    return z.new_tensor([Q0 - DQ, Q0 + DQ])


def invert_quote(t):
    lo = torch.full_like(t, Q0 - DQ)
    hi = torch.full_like(t, Q0 + DQ)
    for _ in range(44):
        mid = (lo + hi) / 2
        up = boundary(mid) < t
        lo, hi = torch.where(up, mid, lo), torch.where(up, hi, mid)
    return (lo + hi) / 2


def band(lo, hi, a, b):
    l = torch.maximum(lo - PAD, a)
    h = torch.minimum(hi + PAD, b)
    if not bool((l <= h).all()):
        raise ValueError("empty interval")
    return l, h


def coordinates(received, bits):
    if (
        type(bits) != int
        or not 1 <= bits <= 44
        or received.dtype != torch.float64
        or received.ndim < 3
        or received.numel() == 0
        or received.size(-1) != 2
        or not bool(torch.isfinite(received).all())
    ):
        raise ValueError("price profile")
    val = received * 2**bits
    if not torch.equal(val.round(), val):
        raise ValueError("message not on grid")
    eps = 2.0 ** (-bits - 1)
    a, b = boundary(constants(val))
    l, h = band(received - eps, received + eps, a, b)
    low, high = ((invert_quote(torch.stack([l, h])) - Q0) / DQ).unbind(0)
    return band(low, high, val.new_tensor(-1.0), val.new_tensor(1.0))


def rates(lo, hi):
    mid = 0.5 * (lo + hi)
    radius = 0.5 * (hi - lo)
    z = torch.zeros_like(mid[:, 0])
    old, r_old, p, rp, pp, rpp = z, z, z, z, z, z
    vs = []
    rs = []
    for a, d in zip(mid.unbind(1), radius.unbind(1), strict=True):
        j = (a - 0.5 * old + 0.5).clamp(0.0, 1.0)
        low, high = torch.zeros_like(a), torch.ones_like(a)
        for _ in range(44):
            m = (low + high) / 2
            up = flux(m, p, pp, RHO) < j
            low, high = torch.where(up, m, low), torch.where(up, high, m)
        v = (low + high) / 2
        dr = (d + 0.5 * r_old + (4 * RHO / 3) * rp + (2 * RHO / 3) * rpp) / (
            1 - RHO
        ) + PAD
        vs.append(v)
        rs.append(dr)
        old, r_old, p, rp, pp, rpp = a, d, v, dr, p, rp
    return torch.stack(vs, 1), torch.stack(rs, 1)


def h_inverse(h, q, right):
    lo = torch.full_like(q, XMIN)
    hi = torch.full_like(q, XMAX)
    if not right and bool((h < 0).any()):
        raise ValueError("negative bound")
    if right and bool((h > signed(lo, q) + PAD).any()):
        raise ValueError("above maximum")
    for _ in range(48):
        mid = (lo + hi) / 2
        up = signed(mid, q) > h
        lo, hi = torch.where(up, mid, lo), torch.where(up, hi, mid)
    if right:
        return torch.where(h <= 0, torch.full_like(hi, XMAX), hi)
    return lo


@torch.no_grad()
def enclose(received, bits, k):
    """Cold stream [batch, time, ..., 2]. No gradient through quantization or projection."""
    if type(k) != int or k not in (1, 8):
        raise ValueError("gain")
    v, d = rates(*coordinates(received, bits))
    qlo, qhi = constants(received)
    b1, b2 = boundary(torch.stack((qlo, qhi)))
    g1, g2 = gain(b1, k), gain(b2, k)
    top = K / (R * put_level(b2)[0])
    cap = rate(torch.stack([top, g1 * top]))
    u, w = band(v - d, v + d, torch.zeros_like(v), cap)
    lower = torch.sqrt(u / (1 - u))
    upper = torch.sqrt(w / (1 - w))
    # The ratio is not required if the lower rate can be zero.
    a = torch.where(upper[..., 0] > 0, lower[..., 1] / upper[..., 0], g2)
    b = torch.where(lower[..., 0] > 0, upper[..., 1] / lower[..., 0], g1)
    if bool(((upper[..., 0] == 0) & (lower[..., 1] > 0)).any()):
        raise ValueError("silent mismatch")
    gl, gh = band(a, b, g2, g1)
    pb = REF * (1 + (torch.stack([gh, gl]) - 1) / k)
    prices = DELTA * (ETA * K / R - (ETA + GAMMA) * pb) / ((ETA - 1) * (DELTA + ALPHA))
    left, right = invert_quote(prices).unbind(0)
    left, right = band(left, right, qlo, qhi)
    # Intersect the two allowed ranges for the positive part of H.
    low_h = torch.maximum(lower[..., 0], lower[..., 1] / gh)
    high_h = torch.minimum(upper[..., 0], upper[..., 1] / gl)
    low_h, high_h = band(low_h, high_h, torch.zeros_like(left), top)
    xmin = h_inverse(high_h, left, False)
    xmax = h_inverse(low_h, right, True)
    xmin, xmax = band(xmin, xmax, left.new_tensor(XMIN), left.new_tensor(XMAX))
    # Expand the two reported q endpoints outward by one ULP. The contract
    # endpoint written .099 rounds differently from the expression .09+.009.
    left = torch.nextafter(left, torch.full_like(left, -torch.inf))
    right = torch.nextafter(right, torch.full_like(right, torch.inf))
    return xmin, xmax, left, right, low_h <= 0
