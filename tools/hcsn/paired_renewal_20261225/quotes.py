"""Reprice actual fixed-coupon He-Xiong contracts at the two output liquidity spreads."""

import math

import torch
from torch import nn

from paired import CENTER, SCALE, RHO

R, DELTA, ALPHA, TAX, C, SIGMA = 0.08, 0.02, 0.6, 0.27, 0.09, 0.23
D = SIGMA**2 / 2
A = (R - DELTA - D) / (SIGMA**2)
Z = math.sqrt(A * A + R / D)
ETA, GAMMA = Z - A, Z + A
Q0, DQ = 0.09, 0.009


def normal(x):
    return torch.erfc(-x / math.sqrt(2)) / 2


def laplace(q):
    root = torch.sqrt(A * A + q / D)
    end = (R - q).exp() * (math.erfc(Z * SIGMA / math.sqrt(2)) / 2)
    return sum((normal(-w * SIGMA) - end) / (Z - w) for w in (root, -root))


def boundary(q):
    """q in [.081,.099], fixed coupon and unit maturity/principal."""
    j = laplace(q)
    f = laplace(q.new_zeros(()))
    gap = 1 - C / q
    disc = (-q).exp()
    cost = (1 - TAX) * C + gap * (1 - disc)
    return (cost / ETA + gap * disc * f + (C / q) * j) / (DELTA / (ETA - 1) + ALPHA * j)


def base():
    with torch.enable_grad():
        q = torch.tensor(Q0, dtype=torch.float64, requires_grad=True)
        b = boundary(q)
        (slope,) = torch.autograd.grad(b, q)
        return b.item(), slope.item()


B0, BPRIME = base()


def integral(p, q, x):
    """Integral from 0 to x of exp(-p u) G_q(u) du, p in {eta,-gamma}."""
    root = torch.sqrt(A * A + q / D)
    c = p + A
    common = (R - q).exp() * (
        math.erfc(c * SIGMA / math.sqrt(2)) / 2 - normal(-x / SIGMA - c * SIGMA)
    )
    total = 0.0
    for w in (root, -root):
        k = c - w
        total = (
            total
            + (
                normal(-w * SIGMA)
                - (-k * x).exp() * normal(-x / SIGMA - w * SIGMA)
                - common
            )
            / k
        )
    return total


def fields(q, x, b):
    """Continuation-side normalized equity, shaped loss, discounted hit. Use float64."""
    gap = 1 - C / q
    disc = (-q).exp()
    cost = (1 - TAX) * C + gap * (1 - disc)

    def source(p):
        def h(a):
            return -torch.expm1(-a * x) / a

        return (
            DELTA * b * h(p - 1)
            - cost * h(p)
            - gap * disc * integral(p, q.new_zeros(()), x)
            - (C / q - ALPHA * b) * integral(p, q, x)
        )

    equity = ((-GAMMA * x).exp() * source(-GAMMA) - (ETA * x).exp() * source(ETA)) / (
        D * (ETA + GAMMA)
    )
    root = torch.sqrt(A * A + q / D)
    g = sum(((w - A) * x).exp() * normal(-x / SIGMA - w * SIGMA) for w in (root, -root))
    return equity / b, g * (2 - g), g


def velocity(u, q):
    b = boundary(q)
    distance = CENTER - SCALE * u + torch.log(B0 / b)
    # The upper guard is in the silent set over the whole specified q interval.
    x = distance.clamp(0.0, 0.5)
    call, put, _ = fields(q, x, b)
    v = (put - call).relu().square()
    return torch.where(distance <= 0.0, torch.ones_like(v), v)


def receive(values):
    """Only the optimal boundaries are public. Normalization is fixed affine."""
    return (values - B0) / (DQ * BPRIME)


def recover(values, previous=None):
    """Monotone inverse, for independent replay at float64 precision."""
    lo, hi = torch.full_like(values, Q0 - DQ), torch.full_like(values, Q0 + DQ)
    if not ((values >= boundary(lo) - 1e-13) & (values <= boundary(hi) + 1e-13)).all():
        raise ValueError("outside quote band")
    for _ in range(44):
        mid = (lo + hi) / 2
        lower = boundary(mid) < values
        lo, hi = torch.where(lower, mid, lo), torch.where(lower, hi, mid)
    y = ((lo + hi) / 2 - Q0) / DQ
    m = sum(y.chunk(2, -1)) / 2
    old = torch.zeros_like(m[:, 0]) if previous is None else previous
    return 0.5 + m - 0.5 * torch.cat([old[:, None], m[:, :-1]], 1)


def step_block(u, state=None, feedback=True):
    if u.ndim != 3 or u.size(1) == 0 or u.dtype != torch.float64:
        raise ValueError("expected nonempty B,T,H float64")
    if state is None:
        phase = torch.zeros_like(u[:, 0])
        y = torch.cat((phase, phase), -1)
    else:
        phase, y = state
    quotes = []
    speeds = []
    for item in u.unbind(1):
        pressure = sum(y.chunk(2, -1)) / 2
        q = Q0 + DQ * pressure if feedback else item.new_tensor(Q0)
        v = velocity(item, q)
        ac = (
            (RHO / math.pi)
            * torch.sin(math.pi * v)
            * torch.cos(2 * math.pi * (phase + 0.5 * v))
        )
        phase = (phase + v).remainder(1.0)
        y = 0.5 * y + torch.cat([v + ac, v - ac], -1) - 0.5
        quotes.append(boundary(Q0 + DQ * y))
        speeds.append(v)
    # The speed tensor is an audit output. No layer reads that side of the tuple.
    return torch.stack(quotes, 1), (phase, y), torch.stack(speeds, 1)


class QuotedNetwork(nn.Module):
    def __init__(self, net, feedback=True):
        super().__init__()
        self.body = net.body
        self.head = net.head
        self.feedback = feedback

    def stream(self, x, states=(None, None)):
        new = []
        for layer, state in zip(self.body, states, strict=True):
            quote, next_state, _ = step_block(layer(x), state, self.feedback)
            new.append(next_state)
            x = receive(quote)
        return x, tuple(new)

    def forward(self, x):
        return self.head(self.stream(x)[0].mean(1))
