"""Derivative-preserving physical transmission of ordered pairs of interior analog states."""

import torch
from abandonment import velocity, contract, put_level, rate
from quotes import Q0, DQ, boundary
from pair_clock import (
    drive,
    final,
    price_decode,
    ordered,
    deriv,
    analytic,
    difference,
    RHO,
    LO,
    HI,
)


def _newton(root, target, fn):
    """Two corrections attach the first and second jets of an implicit scalar inverse."""
    if not torch.is_grad_enabled() or not target.requires_grad:
        return root
    z = root.detach().requires_grad_(True)
    for _ in range(2):
        value = fn(z)
        step = torch.autograd.grad(value, z, torch.ones_like(value), create_graph=True)[
            0
        ]
        if not (step.abs().min() > 1e-8):
            raise ArithmeticError("singular scalar inverse")
        z = z - (value - target) / step
    return z


def ev(u):
    return velocity(u, torch.full_like(u, Q0))


def invert_speed(v):
    if (
        v.dtype != torch.float64
        or not ((v >= LO / 4 - 1e-10) & (v <= HI / 2 + 1e-10)).all()
    ):
        raise ValueError("speed range")
    with torch.no_grad():
        root = drive(v)
        if (ev(root) - v).abs().max() > 1e-12:
            raise ArithmeticError("speed residual")
    return _newton(root, v, ev)


def invert_quotes(price):
    if price.dtype != torch.float64 or not torch.isfinite(price).all():
        raise ValueError("price precision or finiteness")
    with torch.no_grad():
        q = Q0 + DQ * price_decode(price)
        if (boundary(q) - price).abs().max() > 1e-11:
            raise ValueError("price outside band")
    return (_newton(q, price, boundary) - Q0) / DQ


def invert_order(p):
    if (
        p.ndim != 2
        or p.size(1) != 2
        or p.dtype != torch.float64
        or not torch.isfinite(p).all()
    ):
        raise ValueError("expected two finite pressures")
    with torch.no_grad():
        z = ordered(p)
        if (analytic(*z.unbind(1)) - p).abs().max() > 1e-10:
            raise ValueError("pressures outside image")
    if torch.is_grad_enabled() and p.requires_grad:
        for _ in range(2):
            e = analytic(*z.unbind(1)) - p
            z = z - torch.linalg.solve(deriv(z), e[..., None])[..., 0]
    return z


def send(z):
    if (
        z.ndim != 2
        or z.size(1) != 2
        or not ((z >= LO - 1e-10) & (z <= HI + 1e-10)).all()
    ):
        raise ValueError("analog pair")
    want = z * z.new_tensor([0.5, 0.25])
    u = invert_speed(want)
    return final(ev(u))[0]


def receive(price):
    p = invert_quotes(price)
    return invert_order(p), 6 * (p[:, 0] - p[:, 1]) / RHO


def phase(z):
    return 12 * difference(*z.unbind(-1)) / RHO


def option(total):
    x = 0.18 + 0.08 * (total - 1)
    e, p, _, b = contract(x, torch.full_like(x, Q0))
    return rate(p / put_level(b)[0] - e / b)


def shift(u, v, f, r, w):
    a, b, c = w.unbind(-1)
    k = a + 0.5 * b.tanh() * f + 2 * c.tanh() * (r - 0.5)
    return u * (1 - u) * v * (1 - v) * k.tanh()


def step(z, w, n, physical=False, mode="option"):
    """z is normalized to [0,1] and shaped [batch,pairs,2]."""
    s = LO + (HI - LO) * z
    if physical:
        a, f = receive(send(s.reshape(-1, 2)))
        u, v = ((a.reshape_as(z) - LO) / (HI - LO)).unbind(-1)
        f = f.reshape_as(u)
    else:
        u, v = z.unbind(-1)
        f = phase(s)
    if mode == "no_phase":
        f = f * 0.0
    if mode == "no_option":
        r = torch.full_like(u, 0.5)
    elif mode in ("option", "no_phase"):
        r = option(u + v)
    else:
        raise ValueError("mode")
    d = shift(u, v, f, r, w) / n
    return torch.stack([u + d, v - d], -1)


@torch.no_grad()
def unstep(out, w, n, mode="option"):
    u, v = out.unbind(-1)
    total = u + v
    low = (total - 1).clamp_min(0)
    high = total.clamp_max(1)
    r = torch.full_like(u, 0.5) if mode == "no_option" else option(total)
    for _ in range(48):
        x = (low + high) / 2
        y = total - x
        s = LO + (HI - LO) * torch.stack((x, y), -1)
        f = phase(s) if mode != "no_phase" else torch.zeros_like(x)
        test = x + shift(x, y, f, r, w) / n < u
        low, high = torch.where(test, x, low), torch.where(test, high, x)
    x = (low + high) / 2
    return torch.stack([x, total - x], -1)


def layer(x, w, i, n, physical=False, reverse=False, mode="option"):
    p = i % 2
    z = x.roll(p, -1).reshape(len(x), -1, 2)
    y = unstep(z, w, n, mode) if reverse else step(z, w, n, physical, mode)
    return y.reshape_as(x).roll(-p, -1)


def network(x, w, physical=False, mode="option"):
    for i, b in enumerate(w):
        x = layer(x, b, i, len(w), physical, False, mode)
    return x


@torch.no_grad()
def reconstruct(x, w, mode="option"):
    for i in reversed(range(len(w))):
        x = layer(x, w[i], i, len(w), reverse=True, mode=mode)
    return x


class Replay(torch.autograd.Function):
    """First-order VJP using only final activations and parameters across layers."""

    @staticmethod
    def forward(ctx, x, w):
        y = network(x, w)
        ctx.save_for_backward(y, w)
        return y

    @staticmethod
    @torch.autograd.function.once_differentiable
    def backward(ctx, grad):
        state, w = ctx.saved_tensors
        updates = torch.empty_like(w)
        for i in reversed(range(len(w))):
            with torch.no_grad():
                state = layer(state, w[i], i, len(w), reverse=True)
            with torch.enable_grad():
                a = state.detach().requires_grad_(True)
                b = w[i].detach().requires_grad_(True)
                out = layer(a, b, i, len(w))
                grad, u = torch.autograd.grad(out, (a, b), grad)
                updates[i] = u
        return grad, updates
