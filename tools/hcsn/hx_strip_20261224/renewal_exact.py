"""Finite expectation, time adjoint via a tagged cell, and the boundary-layer asymptotic."""

from pathlib import Path
import json
from math import comb, pi, sqrt
from functools import lru_cache
import numpy as np
import torch

import renewal_job as sim
from renewal_job import GAIN as g, BIAS, C as c, A, U, W, B, K, J


@lru_cache(None)
def choose(n):
    return torch.tensor(
        [[comb(r, h) for h in range(n + 1)] for r in range(n + 1)], dtype=torch.double
    )


def expand(n, r):
    w = n - r + 1
    size = (r + 1) * w
    owner = torch.repeat_interleave(torch.arange(len(r)), size)
    ptr = torch.arange(len(owner)) - (size.cumsum(0) - size)[owner]
    h, l = ptr // w[owner], ptr % w[owner]
    rr = r[owner]
    b = choose(n)
    release = b[n - rr, l] * 0.5 ** (n - rr).double()
    return owner, h, l, b[rr, h] * release, release


def prices(x):
    # Normalized equity in a cancellation-resistant basis, independent of the manual slopes.
    y = x.clamp_min(0.0)
    z = (-y).exp()
    gap = -torch.expm1(-y)
    call = (gap.square() * (A * (2 + z) + U * (3 + 2 * z + z * z)) + W * (y * z**4 - gap)) / B
    put = (1 + 3 * y) * z**3
    hit = torch.where(
        x >= 0.0, (0.625 + 0.5 * y) * z * z, 1.0 - 0.375 * torch.exp(2 * x.clamp_max(0.0))
    )
    return (9 * call + 27 * put) / 64, hit


def payoff(b, a, kind):
    return b if kind == "b" else b * b + 0.3 * a * (1 - b)


def graph(n, x, kind, detach=False, save=False):
    b = x[:1]
    r = torch.full((1,), n // 2, dtype=torch.long)
    mass = torch.ones_like(b)
    layers = []
    for u in x[1:]:
        s, f = prices(BIAS - u - g * b)
        owner, h, l, k, release = expand(n, r)
        hit = f[owner]
        prob = k * hit**h * (1 - hit) ** (r[owner] - h)
        if save:
            layers.append((b, r, mass, prob, owner, h, release))
        mass = mass[owner] * (prob.detach() if detach else prob)
        b = 0.25 * b[owner] + s[owner] + c * (h.double() / n)
        r = r[owner] - h + l
    a = r.double() / n
    y = payoff(b, a, kind)
    assert abs(float(mass.sum().detach()) - 1) < 1.0e-10
    if save:
        return layers, b, a, y
    return mass @ y


@torch.no_grad()
def adjoint(n, x, kind):
    layers, b, a, y = graph(n, x, kind, save=True)
    paths = len(b)
    dy = torch.ones_like(b) if kind == "b" else 2 * b - 0.3 * a
    delta = []
    for (bb, r, mass, weight, i, h, release), u in zip(layers[::-1], x[1:].flip(0), strict=True):

        def add(v):
            return torch.zeros_like(bb).index_add_(0, i, v)

        _, f, sx, fx = sim.fields(BIAS - u - g * bb)
        j = torch.where(h < r[i])[0]
        # Next hit count keeps the same release count and parent.
        r1 = r[i[j]]
        num = h[j]
        more = j + n - r1 + 1
        assert torch.equal(i[j], i[more]) and torch.equal(h[more], num + 1)
        p = f[i[j]]
        w = choose(n)[r1 - 1, num] * p**num * (1 - p) ** (r1 - 1 - num) * release[j]
        law = torch.zeros_like(bb).index_add_(0, i[j], w)
        assert (law - (r > 0).double()).abs().max() < 1.0e-12
        forced = torch.zeros_like(bb).index_add_(0, i[j], n * w * (y[more] - y[j]))
        db = add(weight * dy)
        du = -sx * db - r.double() / n * fx * forced
        delta.append(float(du @ mass))
        dy = 0.25 * db + g * du
        y = add(weight * y)
    delta.append(float(dy[0]))
    return paths, float(y[0]), np.asarray(delta[::-1])


def limit(x, kind):
    b = x[0]
    a = 0.5
    for u in x[1:]:
        s, f = prices(BIAS - u - g * b)
        b, a = 0.25 * b + s + c * a * f, 0.5 + 0.5 * a - a * f
    return payoff(b, a, kind)


def finite(n, steps, kind):
    ref = sim.references((steps,))[0]
    drives = [sim.drive(i) for i in range(steps - 1)] + [ref[2]]
    x = torch.tensor([0.5] + drives, dtype=torch.double, requires_grad=True)

    def grad(y):
        return torch.autograd.grad(y, x)[0].numpy()

    output = graph(n, x, kind)
    bp = grad(output)
    frozen = grad(graph(n, x, kind, detach=True))
    target = limit(x, kind)
    lg = grad(target)
    paths, value, tag = adjoint(n, x.detach(), kind)
    assert abs(value - float(output.detach())) < 1.0e-11 and abs(bp - tag).max() < 1.0e-10

    @torch.no_grad()
    def fd(e):
        def diff(d):
            return float(graph(n, x + d, kind) - graph(n, x - d, kind)) / (2 * e)

        return np.array([diff(d) for d in e * torch.eye(len(x), dtype=x.dtype)])

    fd1 = fd(2.0e-6)
    fd2 = fd(1.0e-6)
    err = abs(2 * fd2 - fd1 - bp).max()
    assert err < 1.0e-6
    return dict(
        n=n,
        t=steps,
        kind=kind,
        x=x.tolist(),
        paths=paths,
        value=value,
        limit=float(target.detach()),
        true=bp.tolist(),
        frozen=frozen.tolist(),
        tag=tag.tolist(),
        continuous=lg.tolist(),
        fd1=float(abs(fd1 - bp).max()),
        extrapolated=float(err),
    )


def asymptotic():
    d2 = (9 * ((K + J) / B - 3) - 243) / 64
    return (-d2 - 2 * c * 7 / 16) * g * c * sqrt(0.5 * (5 / 8) * (3 / 8) / (2 * pi))


@torch.no_grad()
def two(n, margin):
    # Integrate out release given the hit count. Terminal expected boundary is affine in a.
    half = n // 2
    p = 5 / 8
    mode = int((half + 1) * p)
    # Normalized probability by ratios. The two tails can safely underflow at this scale.
    up = np.arange(mode + 1, half + 1, dtype=float)
    dn = np.arange(mode - 1, -1, -1, dtype=float)
    prob = np.r_[
        np.cumprod((dn + 1) / (half - dn) * ((1 - p) / p))[::-1],
        1.0,
        np.cumprod((half - up + 1) / up * (p / (1 - p))),
    ]
    prob = torch.from_numpy(prob / prob.sum())
    h = torch.arange(half + 1, dtype=torch.float64)
    assert abs(float(prob @ h) - half * p) < 1.0e-7
    assert abs(float(prob @ (h - half * p) ** 2) - half * p * (1 - p)) < 1.0e-6
    a = 0.75 - h / n
    b = 0.125 + 27 / 64 + c * h / n
    mean = 0.125 + 27 / 64 + c * p / 2
    final = BIAS - g * mean - margin
    y, db, _, du = sim.last(b, a, final)
    lower, _, _, _ = sim.last(b + c / n, a - 1 / n, final)
    rest = (half - h) / (half * (1 - p))
    pen = 0.5 * 0.75 * rest * n * (lower - y)
    finite = [float(prob @ v) for v in (y, pen, du)]
    ref = sim.references((2,))[sim.MARGINS.index(margin)][3]
    d = finite[2] - ref[2]
    return dict(
        n=n,
        margin=margin,
        population=finite,
        continuous=ref,
        scaled=d * (sqrt(n) if not margin else n),
    )


def run():
    torch.set_num_threads(1)
    cases = []
    for n, t in [(2, 8), (4, 5), (8, 3), (16, 2)]:
        for kind in ("b", "mixed"):
            doc = finite(n, t, kind)
            print(n, t, kind, doc["paths"], doc["extrapolated"], flush=True)
            cases.append(doc)
    series = []
    for n in (2, 4, 8, 16, 64, 256, 1024, 4096, 16384, 65536, 262144, 1048576, 4194304):
        for m in sim.MARGINS:
            series.append(two(n, m))
        print(n, series[-2]["scaled"], series[-1]["scaled"], flush=True)
    return dict(leading=asymptotic(), cases=cases, series=series)


if __name__ == "__main__":
    Path("renewal_exact.json").write_text(json.dumps(run(), allow_nan=False, indent=2) + "\n")
