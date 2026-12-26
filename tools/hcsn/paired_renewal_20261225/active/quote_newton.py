"""Projected scalar Newton inverse and explicit VJP for fixed-contract pairs."""

import math
import torch
from quotes import Q0, C, TAX, DELTA, D, ALPHA, GAMMA, ETA, B0, integral
from quote_inverse import layer, LO, HI, network


def steps(n):
    if not isinstance(n, int) or n < 1:
        raise ValueError("depth")
    error = 1 / (16 * n)
    factor = 33 / (16 * n - 9)
    k = 0
    while error > 2.5e-16:
        error = factor * error**2
        k += 1
    return k, error


def contract_pair(total):
    x = 0.18 + 0.08 * (total - 1)
    q = x.new_tensor(Q0)
    assert Q0 == C

    def source(p):
        def J(a):
            return -torch.expm1(-a * x) / a

        return (
            DELTA * B0 * J(p - 1)
            - (1 - TAX) * C * J(p)
            - (1 - ALPHA * B0) * integral(p, q, x)
        )

    left = torch.exp(-GAMMA * x)
    u = left * source(-GAMMA)
    v = torch.exp(ETA * x) * source(ETA)
    scale = 1 / (B0 * D * (ETA + GAMMA))
    h = left - (u - v) * scale
    dh = -GAMMA * left + (GAMMA * u + ETA * v) * scale
    pos = h.clamp_min(0)
    denom = (1 + pos.square()).reciprocal()
    return pos.square() * denom, 0.16 * pos * denom.square() * dh


def partial(u, v, w, r):
    a = math.pi * (LO + (HI - LO) * u)
    b = (math.pi / 2) * (LO + (HI - LO) * v)
    f = (-a.sin() + 2 * b.sin() + 4 * (a + b).sin()) / math.pi
    c = (a + b).cos()
    fx = 0.5 * (-a.cos() + 4 * c)
    fy = 0.5 * (b.cos() + 2 * c)
    U = u * (1 - u)
    V = v * (1 - v)
    M = U * V
    ax, ay = (1 - 2 * u) * V, (1 - 2 * v) * U
    intercept, p, q = w.unbind(-1)
    ph, pr = p.tanh(), q.tanh()
    y = (intercept + 0.5 * ph * f + 2 * pr * (r - 0.5)).tanh()
    B = M * (1 - y.square())
    dx = ax * y + B * 0.5 * ph * fx
    dy = ay * y + B * 0.5 * ph * fy
    return M * y, dx, dy, B, f, ph, pr


def recover(out, w, n):
    a, b = out.unbind(-1)
    total = a + b
    low = (total - 1).clamp_min(0)
    high = total.clamp_max(1)
    r, slope = contract_pair(total)
    u = a
    for _ in range(steps(n)[0]):
        d, dx, dy, *_ = partial(u, total - u, w, r)
        u = (u - (n * (u - a) + d) / (n + dx - dy)).clamp(min=low, max=high)
    return torch.stack([u, total - u], -1), r, slope


def adjoint(z, w, n, g, r, slope):
    u, v = z.unbind(-1)
    p, q = g.unbind(-1)
    _, dx, dy, B, f, ph, pr = partial(u, v, w, r)
    t = (p - q) / n
    h = t * B
    price = h * 2 * pr * slope
    grad = torch.stack([p + t * dx + price, q + t * dy + price], -1)
    weight = torch.stack(
        [h, h * 0.5 * f * (1 - ph.square()), h * 2 * (r - 0.5) * (1 - pr.square())], -1
    ).sum(0)
    return grad, weight


def pair(x, i):
    return x.roll(i % 2, -1).reshape(len(x), -1, 2)


def unpair(z, i):
    return z.flatten(1).roll(-(i % 2), -1)


class Newton(torch.autograd.Function):
    @staticmethod
    def forward(ctx, x, w, explicit):
        y = network(x, w)
        ctx.save_for_backward(y, w)
        ctx.explicit = explicit
        return y

    @staticmethod
    @torch.autograd.function.once_differentiable
    def backward(ctx, grad):
        state, w = ctx.saved_tensors
        updates = torch.empty_like(w)
        for i in reversed(range(len(w))):
            z, r, d = recover(pair(state, i), w[i], len(w))
            state = unpair(z, i)
            if ctx.explicit:
                v, updates[i] = adjoint(z, w[i], len(w), pair(grad, i), r, d)
                grad = unpair(v, i)
            else:
                with torch.enable_grad():
                    a = state.detach().requires_grad_(True)
                    b = w[i].detach().requires_grad_(True)
                    out = layer(a, b, i, len(w))
                    grad, updates[i] = torch.autograd.grad(out, (a, b), grad)
        return grad, updates, None
