"""Transmit only the optimal boundary with a fixed nominal contract and optional restart."""

from dataclasses import dataclass
from functools import lru_cache
from math import exp, sqrt, pi, erf, log
import torch
from restart import Start, scalar

WIDTH = 0.012
PROB = 0.45
DIST = 0.2
GAP = 0.25
A0 = 0.011
SPAN = 0.010
PUT = 0.0081
CALL = 0.0041


@dataclass(frozen=True)
class Regime:
    gain: float = 0.24
    recovery: float = 0.25
    leak: float = 0.875


@lru_cache(None)
def constants():
    state = Start(0.0, DIST, GAP)
    base = state.contract(0.0)
    k = PROB * state.discount
    b = k * state.carry
    center = float(scalar(A0, b, WIDTH))
    scale = SPAN / (1 - b)
    lo = float(scalar(A0 - SPAN, b, WIDTH))
    hi = float(scalar(A0 + SPAN, b, WIDTH))
    if not (0 < b < 1 and A0 + SPAN < k * state.intercept and 0 < lo < center < hi):
        raise ValueError("inadmissible drive")
    rest = state.contract(center)
    ends = [state.contract(t) for t in (lo, hi)]
    if not max(u.weight for u in ends) < min(u.cap for u in ends):
        raise ValueError("option outside strip")
    v = base.B * exp(DIST)
    if v <= ends[1].B:
        raise ValueError("stopped observation")
    init = rest.moments(0.0, DIST + log(base.B / rest.B))
    return state, base, b, center, scale, lo, hi, v, float(init[1]), float(init[2])


def scale():
    t, _, _, r, l, *_ = constants()
    return t.base + t.slope * r, t.slope * l


def normalize(boundary):
    x, s = scale()
    return (boundary - x) / s


def denormalize(z):
    x, s = scale()
    return x + s * z


def incentive(d):
    return A0 + SPAN * d.tanh()


def reserve(a):
    # The discriminator is uniformly positive on the interior branch.
    b = constants()[2]
    edge = WIDTH * (1 - b / 2)
    u = a.clamp(0.0, edge)
    y = 2 * u / (1 + torch.sqrt(1 - (2 * b / WIDTH) * u))
    return torch.where(a >= edge, (a - WIDTH / 2) / (1 - b), y.square() / (2 * WIDTH))


def boundary(d):
    t = constants()[0]
    return t.base + t.slope * reserve(incentive(d))


def drive(y):
    t = constants()[0]
    b = constants()[2]
    r = (y - t.base) / t.slope
    net = torch.where(r < WIDTH / 2, torch.sqrt((2 * WIDTH) * r), r + WIDTH / 2) - b * r
    v = (net - A0) / SPAN
    if not bool(((r > 0) & (v.abs() < 1)).all()):
        raise ValueError("not in the open reachable interval")
    return torch.atanh(v)


def prices(y):
    """Given the received B, compute X_R/B and the pasted inventory default loss."""
    t, o, _, _, _, _, _, v, _, _ = constants()
    p = o.p
    r, q, m = p.r, p.q, p.m
    u = (y - t.base) / t.slope
    x = torch.log(v / y)
    a = o.a
    s = o.s
    death = torch.exp(-o.gamma * x)
    D = o.D
    A = o.A
    Q = (p.alpha * y - p.coupon / q) / m

    def kernel(k):
        root = sqrt(a * a + 2 * k / o.var)
        pos = torch.exp((root - a) * x) * torch.special.ndtr(-x / s - root * s)
        neg = torch.exp((-root - a) * x) * torch.special.ndtr(-x / s + root * s)
        return pos + neg, neg - pos

    h0 = kernel(0.0)[0]
    hq, odd = kernel(q)
    hr = kernel(r)[0]
    tail = death - hr
    tq = (hq + exp((r - q) * m) * tail - death) / (r - q)
    tf = (h0 + exp(r * m) * tail - death) / r
    excess = (v - y * death) - (o.cost + r * u) * ((1 - death) / r) - D * tf + Q * tq

    def slope(k):
        root = sqrt(a * a + 2 * k / o.var)
        return -a - root * erf(root * s / sqrt(2)) - sqrt(2 / pi) * exp(-0.5 * (root * s) ** 2) / s

    zq = sqrt(a * a + 2 * q / o.var)
    j = x * odd / (o.var * zq)
    jp = erf(zq * s / sqrt(2)) / (o.var * zq)
    sp = D * slope(0.0) - Q * slope(q)

    def inventory(f, g, h):
        return (A * (g - exp(-q * m) * f) / q + Q * (h - m * g)) / m

    sm = inventory(slope(0.0), slope(q), jp)
    w = sp / (sp - sm)
    loss = (1 - w) * (D * h0 - Q * hq) + w * inventory(h0, hq, j)
    loss0 = (1 - w) * (D - Q) + w * inventory(1.0, 1.0, 0.0)
    return excess / y, loss / loss0


def channels(y):
    c, p = prices(y)
    c0, p0 = constants()[-2:]
    return (c0 - c) / CALL, (p - p0) / PUT


def feedback(msg, mode=Regime(), fn=channels):
    """Input shape (...,time,feature), return the next-frame feedback for every message."""
    c, p = fn(msg)
    past = torch.zeros_like(c[..., 0, :])
    out = []
    for q in c.unbind(-2):
        past = mode.leak * past + (1 - mode.leak) * q
        out.append(past)
    return mode.gain * p - mode.recovery * torch.stack(out, -2)


def recurrence(x, mode=Regime(), carry=None, fn=channels):
    """Zero state is the analytic resting price; columns of x are independent cells."""
    if x.ndim < 2 or x.size(-2) < 1 or x.dtype != torch.double:
        raise ValueError("nonempty double path required")
    h = s = 0.0 if carry is None else None
    if carry is not None:
        h, s = carry
    rows = []
    for u in x.unbind(-2):
        y = boundary(u + h)
        c, p = fn(y)
        s = mode.leak * s + (1 - mode.leak) * c
        h = mode.gain * p - mode.recovery * s
        rows.append(y)
    return torch.stack(rows, -2), (h, s)


def inverse(msg, mode=Regime(), fn=channels):
    d = drive(msg)
    f = feedback(msg, mode, fn)
    return torch.cat([d[..., :1, :], d[..., 1:, :] - f[..., :-1, :]], -2)


def write(x, target, mode=Regime()):
    """Recover one shared affine layer. Reject hidden targets outside its column space."""
    rhs = inverse(target, mode).flatten(0, -2)
    a = x.flatten(0, -2)
    a = torch.cat((a, torch.ones_like(a[:, :1])), 1)
    sol = torch.linalg.lstsq(a, rhs, driver="gelsd")
    if (a @ sol.solution - rhs).abs().max() > 1e-8:
        raise ValueError("inconsistent shared affine constraints")
    return sol.solution[:-1], sol.solution[-1], int(sol.rank)


def aligned(template):
    """Cache an exactly matched resting computation for this evaluation layout."""
    origin = boundary(torch.zeros_like(template))
    c0, p0 = channels(origin)

    def observe(y):
        c, p = channels(y)
        if y.ndim == template.ndim + 1:
            return c - c0.unsqueeze(-2), p - p0.unsqueeze(-2)
        return c - c0, p - p0

    return observe
