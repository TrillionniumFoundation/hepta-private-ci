"""Decode two ordered analog inputs from only the last pair of He-Xiong quotes."""

from pathlib import Path
import hashlib
import json
import math

import torch

from abandonment import transmit, velocity
from quotes import Q0, DQ, boundary

LO = 1 / 6
HI = 2 / 3
RHO = 0.85
N = 257
BITS = 30


def drive(rate):
    lower, upper = torch.full_like(rate, -1.25), torch.zeros_like(rate)
    q = torch.full_like(rate, Q0)
    for _ in range(48):
        mid = 0.5 * (lower + upper)
        under = velocity(mid, q) < rate
        lower = torch.where(under, mid, lower)
        upper = torch.where(under, upper, mid)
    return 0.5 * (lower + upper)


def source(x, y):
    speeds = torch.stack([x * 0.5, y * 0.25], -1)
    v = drive(speeds)
    actual = velocity(v, torch.full_like(v, Q0))
    err = float((actual - speeds).abs().max())
    if err > 1e-12:
        raise ArithmeticError("speed")
    return actual, v, err


def final(v, rho=RHO):
    w = v.reshape(-1, 2, 1).expand(-1, 2, 2)
    msg, state = transmit(w, rho=rho)
    return msg[:, 1], state[-1]


def difference(x, y):
    a = math.pi * x
    b = 0.5 * math.pi * y
    return (
        RHO / (12 * math.pi) * (-torch.sin(a) + 2 * torch.sin(b) + 4 * torch.sin(a + b))
    )


def analytic(x, y):
    m = 0.25 * (x + y) - 0.75
    d = difference(x, y)
    return torch.stack([m + d, m - d], -1)


def price_decode(prices):
    low = torch.full_like(prices, Q0 - DQ)
    high = torch.full_like(prices, Q0 + DQ)
    for _ in range(46):
        mid = 0.5 * (low + high)
        mask = boundary(mid) < prices
        low = torch.where(mask, mid, low)
        high = torch.where(mask, high, mid)
    return (0.5 * (low + high) - Q0) / DQ


def ordered(pressure):
    total = ((pressure.sum(-1) + 1.5) * 2).clamp(2 * LO, 2 * HI)
    d = 0.5 * (pressure[:, 0] - pressure[:, 1])
    left = (total - HI).clamp_min(LO)
    right = (total - LO).clamp_max(HI)
    for _ in range(45):
        x = 0.5 * (left + right)
        below = difference(x, total - x) > d
        left = torch.where(below, x, left)
        right = torch.where(below, right, x)
    x = 0.5 * (left + right)
    return torch.stack([x, total - x], 1)


def deriv(z):
    x, y = z.unbind(-1)
    a = math.pi * x
    b = math.pi * y / 2
    dx = RHO / 12 * (-a.cos() + 4 * (a + b).cos())
    dy = RHO / 12 * (b.cos() + 2 * (a + b).cos())
    return torch.stack(
        [
            torch.stack([0.25 + dx, 0.25 + dy], 1),
            torch.stack([0.25 - dx, 0.25 - dy], 1),
        ],
        1,
    )


def codebook():
    z = torch.tensor([[LO, LO], [LO, HI], [HI, LO], [HI, HI]], dtype=torch.float64)
    v, u, err = source(*z.unbind(-1))
    prices, pressure = final(v)
    zero, _ = final(v, 0.0)
    same, _ = final(torch.stack([v[:, 0], v[:, 1] * 2], 1))
    words = (prices * (1 << BITS)).round().long()
    sep = min(
        int((a - b).abs().max()) for i, a in enumerate(words) for b in words[i + 1 :]
    )
    assert torch.equal((zero[1] * (1 << BITS)).round(), (zero[2] * (1 << BITS)).round())
    return dict(
        analog=z.tolist(),
        u=u.tolist(),
        error=err,
        pressure=pressure.tolist(),
        price=prices.tolist(),
        no_phase=zero.tolist(),
        equal_scale=same.tolist(),
        words=words.tolist(),
        minimum_linf=sep,
        radius=(sep - 1) // 2,
    )


def jacobian():
    probe = (
        torch.rand(
            (256, 2),
            generator=torch.Generator().manual_seed(23551),
            dtype=torch.float64,
        )
        * (HI - LO)
        + LO
    )
    probe.requires_grad_(True)
    y = analytic(*probe.unbind(-1))
    auto = torch.stack(
        [
            torch.autograd.grad(t.sum(), probe, retain_graph=True)[0]
            for t in y.unbind(-1)
        ],
        1,
    )
    exact = deriv(probe)
    chain = torch.linalg.inv(exact) @ auto
    return dict(
        jacobian=float((exact - auto).detach().abs().max()),
        inverse=float((chain - torch.eye(2)).detach().abs().max()),
    )


@torch.no_grad()
def evaluate():
    p = torch.linspace(LO, HI, N, dtype=torch.float64)
    points = torch.cartesian_prod(p, p)
    x, y = points.unbind(-1)
    # Identical scalar values in each coordinate need be repriced only once.
    v, _, err = source(p, p)
    rates = torch.stack([v[:, 0].repeat_interleave(N), v[:, 1].repeat(N)], 1)
    prices, pressure = final(rates)
    direct = analytic(x, y)
    mismatch = float((pressure - direct).abs().max())
    true = ordered(price_decode(prices))
    inferr = float((true - points).abs().max())
    assert mismatch < 1e-12 and inferr < 1e-9
    off, _ = final(rates, 0.0)
    swap = off.reshape(N, N, 2).transpose(0, 1).reshape_as(off)
    off_error = float((swap - off).abs().max())
    assert off_error < 1e-12
    tests = []
    for bits in [8, 10, 12, 14, 16, 18, 20, 24, 30]:
        raw = (prices * (1 << bits)).round().long()
        px = price_decode(raw.double() / (1 << bits))
        inv = ordered(px)
        e = (inv - points).abs().amax(-1)
        order = torch.sign(inv[:, 0] - inv[:, 1])
        tests.append(
            dict(
                bits=bits,
                max=float(e.max()),
                mean=float(e.mean()),
                pressure=float((px - pressure).abs().max()),
                distinct=int(torch.unique(raw[:, 0] * (2 << bits) + raw[:, 1]).numel()),
                reversal=int(((x != y) & (order != torch.sign(x - y))).sum()),
            )
        )
    j = deriv(points)
    return dict(
        n=N,
        inputs=len(points),
        physical=err,
        pressure=mismatch,
        error=inferr,
        off_error=off_error,
        determinant=float(torch.linalg.det(j).min()),
        max_actual_inverse=float(torch.linalg.inv(j).abs().sum(-1).max()),
        quantized=tests,
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    print(
        json.dumps(
            dict(
                baseline=codebook(),
                differential=jacobian(),
                grid=evaluate(),
                source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            ),
            indent=1,
            allow_nan=False,
        )
    )
