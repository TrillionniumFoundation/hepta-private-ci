"""A shared stopping problem with a counterfactual mandatory financing value.

All public physical formulas use float64. Inputs must stay in the quoted contract band.
An analytic continuation is only used to evaluate the mandatory baseline.
"""

import math

import torch
from quotes import ALPHA, B0, DELTA, DQ, ETA, GAMMA, Q0, TAX, C, R, boundary, fields

K = 1 + (1 - TAX) * C
RHO = 0.25
HI = 1.75


def put_level(b):
    linear = (DELTA + ALPHA) * b / DELTA
    level = (ETA * K / R - (ETA - 1) * linear) / (ETA + GAMMA)
    return level, linear, (K / R - linear - level)


def contract(distance, q, *, clip=False):
    """Return unnormalized equity E, option P, forced value U and the free boundary."""
    if distance.dtype != torch.float64 or q.dtype != torch.float64:
        raise TypeError("use float64")
    b = boundary(q)
    pb, l, c = put_level(b)
    x = distance.clamp_max(HI) if clip else distance
    pos = x.clamp_min(0)
    neg = x.clamp_max(0)
    e = fields(q, pos, b)[0] * b
    # Enforce the exact two contact data even when closed-form cancellation rounds.
    e = torch.where(x > 0, e, 0.0)
    stop = pb - l * torch.expm1(neg) - c * torch.expm1(ETA * neg)
    p = torch.where(x < 0, stop, pb * torch.exp(-GAMMA * pos))
    return e, p, e - p, b


def rate(h):
    k = h.relu().square()
    return k / (1 + k)


def inputs(u, q):
    return -u / GAMMA + torch.log(B0 / boundary(q))


def velocity(u, q, mode="option"):
    x = inputs(u, q)
    e, p, _, b = contract(x, q, clip=True)
    pb = put_level(b)[0]
    if mode == "scalar":
        return rate((p - e) / pb)
    if mode == "exponential":
        return rate(torch.exp((-GAMMA * x).clamp_max(20)) - e / b)
    if mode != "option":
        raise ValueError("mode")
    return rate(p / pb - e / b)


def split_rate(x, q):
    e, p, _, b = contract(x, q, clip=True)
    a = e / b
    pi = p / put_level(b)[0]
    return torch.stack((rate(pi - 0.5 * a), rate(pi - 1.5 * a)), -1)


def inverse_rate(r):
    if r.shape[-1] != 2 or not bool(((r > 0) & (r < 0.5)).all()):
        raise ValueError("both active and on continuation side")
    h = torch.sqrt(r / (1 - r))
    a = h[..., 0] - h[..., 1]
    pi = h[..., 0] + 0.5 * a
    x = -torch.log(pi) / GAMMA
    lo, hi = torch.full_like(a, Q0 - DQ), torch.full_like(a, Q0 + DQ)

    def equity(q):
        return fields(q, x, boundary(q))[0]

    if not bool(
        ((x > 0) & (a >= equity(hi) - 1.0e-12) & (a <= equity(lo) + 1.0e-12)).all()
    ):
        raise ValueError("unattainable pair")
    for _ in range(45):
        mid = (lo + hi) / 2
        up = equity(mid) > a
        lo, hi = torch.where(up, mid, lo), torch.where(up, hi, mid)
    return x, (lo + hi) / 2


def flux(v, lag1, lag2, rho=RHO):
    t = 2 * math.pi
    a = t * lag1
    c = t * (lag1 + lag2)
    d = t * v
    offset = (rho / (3 * t)) * (
        torch.sin(d) + torch.sin(a + d) - torch.sin(a) + torch.sin(c + d) - torch.sin(c)
    )
    return v + offset * v.new_tensor([1, -1])


def transmit(v, state=None, rho=RHO):
    """Input [batch,time,*,2]. Deliver only the two physical boundaries."""
    if state is None:
        z = torch.zeros_like(v[:, 0])
        state = z, z, z
    last, prev, y = state
    msgs = []
    for u in v.unbind(1):
        y = 0.5 * y + flux(u, last, prev, rho) - 0.5
        msgs.append(boundary(Q0 + DQ * y))
        last, prev = u, last
    return torch.stack(msgs, 1), (last, prev, y)


def quotes_to_coordinates(msg):
    lo, hi = torch.full_like(msg, Q0 - DQ), torch.full_like(msg, Q0 + DQ)
    if not bool(((msg >= boundary(lo) - 1e-12) & (msg <= boundary(hi) + 1e-12)).all()):
        raise ValueError("boundary range")
    for _ in range(45):
        mid = (lo + hi) / 2
        up = boundary(mid) < msg
        lo, hi = torch.where(up, mid, lo), torch.where(up, hi, mid)
    return (0.5 * (lo + hi) - Q0) / DQ


def causal_inverse(y, state=None, rho=RHO):
    if state is None:
        z = torch.zeros_like(y[:, 0])
        state = z, z, z
    last, prev, old = state
    restored = []
    for u in y.unbind(1):
        target = (u - 0.5 * old + 0.5).clamp(0.0, 1.0)
        lo, hi = torch.zeros_like(u), torch.ones_like(u)
        for _ in range(46):
            mid = (lo + hi) / 2
            up = flux(mid, last, prev, rho) < target
            lo, hi = torch.where(up, mid, lo), torch.where(up, hi, mid)
        v = (lo + hi) / 2
        restored.append(v)
        last, prev, old = v, last, u
    return torch.stack(restored, 1), (last, prev, old)
