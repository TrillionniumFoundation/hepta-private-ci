"""Green integral of mandatory financing, option complementarity, timing and observability."""

import json
import math

import numpy as np
import torch
from quotes import ALPHA, B0, DELTA, DQ, Q0, SIGMA, TAX, C, R
from scipy.integrate import quad
from scipy.optimize import brentq
from scipy.special import ndtr

from abandonment import (
    HI,
    causal_inverse,
    contract,
    inverse_rate,
    put_level,
    quotes_to_coordinates,
    split_rate,
    transmit,
    velocity,
)


def tensor(x):
    return torch.as_tensor(x, dtype=torch.float64)


def green(s):
    # Independent quadrature for the resolvent. Never use closed-form J or the put formula.
    mu = R - DELTA - SIGMA**2 / 2
    v = SIGMA**2 / 2
    k = mu / (2 * v)
    z = math.sqrt(k * k + R / v)
    a, g = z - k, z + k

    def hit(x, q):
        r = math.sqrt(k * k + q / v)
        return sum(
            math.exp((j - k) * x) * ndtr(-x / SIGMA - j * SIGMA) for j in [r, -r]
        )

    def cash(x, b):
        if x <= 0:
            return (DELTA + ALPHA) * b * math.exp(x) - 1 - (1 - TAX) * C
        price = (
            C / s
            + (1 - C / s) * math.exp(-s) * (1 - hit(x, 0))
            + (ALPHA * b - C / s) * hit(x, s)
        )
        return DELTA * b * math.exp(x) - 1 - (1 - TAX) * C + price

    def area(f, u, w):
        return quad(
            f, u, w, points=[0] if u < 0 < w else None, epsabs=1e-12, epsrel=1e-12
        )[0]

    def tail(x, b):
        l = max(12.0, x)
        # Exact affine-exponential part above 12. Gaussian first-passage tail is negligible.
        constant = C / s + (1 - C / s) * math.exp(-s) - 1 - (1 - TAX) * C
        return math.exp(-a * (l - x)) * (
            DELTA * b * math.exp(l) / (a - 1) + constant / a
        )

    def high(x, b):
        return area(lambda t: math.exp(-a * (t - x)) * cash(t, b), x, 12) + tail(x, b)

    b = brentq(lambda b: high(0, b), 0.9, 1.3, xtol=3e-15, rtol=1e-15)

    def mandatory(x):
        neg = area(lambda t: math.exp(g * (t - x)) * cash(t, b), -40, x)
        return (neg + high(x, b)) / (v * (a + g))

    def continuation(x):
        if x <= 0:
            return 0.0
        return (
            area(lambda t: math.exp(g * (t - x)) * cash(t, b), 0, x) + high(x, b)
        ) / (v * (a + g))

    return b, mandatory, continuation, lambda x: cash(x, b), a, g, v, mu


def compare(s):
    b, u0, e0, cash, a, g, d, mu = green(s)
    q = tensor(s)
    grid = [
        -8.0,
        -2.0,
        -1.0,
        -0.3,
        -0.1,
        -0.01,
        -1e-4,
        0.0,
        1e-4,
        0.01,
        0.05,
        0.2,
        0.35,
        0.5,
        0.8,
        1.25,
        HI,
    ]
    x = tensor(grid).requires_grad_()
    e, p, u, bq = contract(x, q)
    du = torch.autograd.grad(u.sum(), x, create_graph=True)[0]
    d2u = torch.autograd.grad(du.sum(), x)[0]
    u = u.detach().numpy()
    e = e.detach().numpy()
    p = p.detach().numpy()
    mask = np.asarray(grid) != 0
    residual = (
        R * u
        - mu * du.detach().numpy()
        - d * d2u.numpy()
        - np.array([cash(t) for t in grid])
    )
    uf = np.array([u0(t) for t in grid])
    ef = np.array([e0(t) for t in grid])
    pf = ef - uf
    assert max(cash(t) for t in grid if t <= 0) < 0
    assert (p - np.maximum(-u, 0) > -1.0e-12).all()
    assert max(abs(residual[mask])) < 1.0e-9
    pb = put_level(bq)[0].item()
    exact = -g * pb
    slopes = []
    for step in [1e-3, 1e-4, 1e-5]:

        def put(t):
            return e0(t) - u0(t)

        slopes.append([step, (put(0) - put(-step)) / step, (put(step) - put(0)) / step])
    assert max(abs(np.array(slopes[-1][1:]) - exact)) < 0.001
    return dict(
        q=s,
        b=b,
        b_error=abs(float(bq) - b),
        level=pb,
        derivative=exact,
        fd=slopes,
        e_error=float(max(abs(e - ef))),
        u_error=float(max(abs(u - uf))),
        p_error=float(max(abs(p - pf))),
        pde=float(max(abs(residual[mask]))),
        cash0=cash(0),
    )


def rank():
    # Ratios are evaluated at fixed relative distance, not at fixed V.
    x = tensor([0.0001, 0.001, 0.01, 0.02, 0.05, 0.1, 0.2, 0.25])
    q = torch.full_like(x, Q0)
    y = torch.stack([x, q], -1).requires_grad_()
    v = split_rate(y[:, 0], y[:, 1])
    j = torch.stack(
        [torch.autograd.grad(h.sum(), y, retain_graph=True)[0] for h in v.unbind(-1)], 1
    )
    sigma = torch.linalg.svdvals(j)
    out = [
        dict(
            x=float(x[i]),
            rates=v[i].detach().tolist(),
            max=float(sigma[i, 0]),
            min=float(sigma[i, 1]),
            inverse=float(1 / sigma[i, 1]),
        )
        for i in range(len(x))
    ]
    scan = []
    for t in [0.081, 0.0855, 0.09, 0.0945, 0.099]:
        d = torch.linspace(0.0001, 1.75, 1501, dtype=torch.float64)
        s = torch.full_like(d, t, requires_grad=True)
        e, _, _, b = contract(d, s)
        der = torch.autograd.grad((e / b).sum(), s)[0]
        assert (der < 0).all()

        def zero(v):
            j, k, _, m = contract(tensor(v), tensor(t))
            return float(k / put_level(m)[0] - j / m)

        scan.append(
            dict(
                q=t,
                root=brentq(zero, 0.1, 0.6),
                largest=float(der.max()),
                smallest=float(der.min()),
            )
        )
    return dict(jacobian=out, scan=scan)


def replay():
    gen = torch.Generator().manual_seed(8621)

    def v():
        return torch.rand(12, 96, 3, dtype=torch.float64, generator=gen)

    x = 0.02 + 0.22 * v()
    q = Q0 + DQ * 0.9 * (2 * v() - 1)
    z = split_rate(x, q)
    m, st = transmit(z)
    y = quotes_to_coordinates(m)
    r, rs = causal_inverse(y)
    xr, qr = inverse_rate(r)
    parts = (1, 2, 11, 3, 19, 60)
    a, b = None, None
    pieces = []
    for chunk in z.split(parts, 1):
        message, a = transmit(chunk, a)
        rr, b = causal_inverse(quotes_to_coordinates(message), b)
        pieces.append(rr)

    def err(l, r):
        return float((l - r).abs().max())

    noise = []
    for bits in (12, 16, 20, 24, 32):
        t = (m * 2**bits).round() / 2**bits
        coord = quotes_to_coordinates(t)
        decoded, _ = causal_inverse(coord)
        noise.append(
            dict(
                bits=bits,
                coord=err(y, coord),
                rate=err(decoded, z),
                ratio=err(decoded, z) / err(y, coord),
            )
        )
        assert noise[-1]["ratio"] <= 6.01
    assert err(x, xr) < 1e-9 and err(q, qr) < 1e-9
    assert err(r, torch.cat(pieces, 1)) < 1e-12
    return dict(
        messages=m.numel(),
        min=float(m.min()),
        max=float(m.max()),
        rate=err(r, z),
        x=err(x, xr),
        q=err(q, qr),
        chunks=err(r, torch.cat(pieces, 1)),
        noise=noise,
    )


def verify():
    torch.set_num_threads(1)
    rows = [compare(t) for t in [0.081, 0.0855, 0.09, 0.0945, 0.099]]
    assert all(
        max(r["e_error"], r["u_error"], r["p_error"], r["b_error"]) < 1.0e-9
        for r in rows
    )
    s = tensor(0.0).requires_grad_()
    value = velocity(s, tensor(Q0))
    deriv = torch.autograd.grad(value, s)[0]
    assert abs(value.item() - 0.5) < 1.0e-9 and abs(deriv.item() - 0.5) < 1.0e-9
    zz = (
        tensor([[-1.1, -0.3, 0.0, 0.01, 0.5, 1.0]]).requires_grad_(),
        tensor(0.09).requires_grad_(),
    )
    checks = [
        torch.autograd.gradcheck(
            lambda u, q: velocity(u, q, mode), zz, eps=2.0e-6, atol=5.0e-5, rtol=1e-4
        )
        for mode in ["option", "scalar", "exponential"]
    ]
    return dict(
        contract=rows,
        base=B0,
        center=value.item(),
        slope=deriv.item(),
        gradcheck=checks,
        rank=rank(),
        transport=replay(),
    )


if __name__ == "__main__":
    print(json.dumps(verify(), indent=1, allow_nan=False))
