"""Enumerate correlated cases and verify count transport, sharp rates and the temporal adjoint."""

import json
from pathlib import Path
import math
import torch
import renewal_group as g
import renewal_exact as e
from renewal_correction import D_S, D_F


def test_law():
    # Marginals, symmetry, count transport with one more individual and endpoint derivatives.
    grid = torch.linspace(0, 1, 1025, dtype=torch.double)
    out = []
    v = 0.0
    for n in range(130):
        m = torch.full_like(grid, n, dtype=torch.long)
        ids, w = g.distribution(m, grid)
        assert w.min() >= 0 and ids.min() >= 0 and ids.max() <= n
        assert (w.sum(1) == 1).all() and ((w * ids).sum(1) == grid * n).all()
        variance = (w * (ids - grid[:, None] * n).square()).sum(1)
        assert torch.equal(variance, g.variance(n * grid, m))
        assert (variance <= 0.25).all() and (variance <= n * grid * (1 - grid)).all()
        v = max(v, float(variance.max()))
        p = torch.zeros(len(grid), 132, dtype=grid.dtype).scatter_add_(1, ids, w)
        assert torch.equal(p[:, : n + 1], p[:, : n + 1].flip((0, 1)))
        c = p.cumsum(1)
        assert (c[1:] <= c[:-1]).all()
        if n:
            assert (c <= old).all() and (old[:, :-1] <= c[:, 1:]).all()
        old = c
        if n < 2:
            continue
        x = (torch.arange(n, dtype=torch.double) + 0.5).requires_grad_()
        ms = torch.full_like(x, n, dtype=torch.long)

        # At all half-integers the left and right derivative is [-1,1] on the pair.
        def energy(z):
            k, p = g.distribution(ms, z / n)
            return (k.double().square() * p).sum(1)

        deriv = torch.autograd.grad(energy(x).sum(), x)[0]
        out.append(float((deriv - 2 * x).abs().max().detach()))
    return dict(grid=len(grid), max_n=n, slope=max(out), variance=v)


def check(n, seq, kind):
    x = torch.tensor(seq, dtype=torch.double, requires_grad=True)
    y = g.graph(n, x, kind)
    bp = torch.autograd.grad(y, x)[0]
    count, value, other = g.adjoint(n, x.detach(), kind)
    limit = e.limit(x, kind)
    target = torch.autograd.grad(limit, x)[0]
    return dict(
        n=n,
        steps=len(x) - 1,
        drive=seq,
        kind=kind,
        paths=count,
        ad=float((other - bp).abs().max()),
        gap=abs(value - float(y.detach())),
        value=value,
        deriv=bp.tolist(),
        mean=float(limit.detach()),
        gradient=target.tolist(),
        dif=float((bp - target)[1:].abs().sum()),
    )


def stop(n):
    row = check(n, [0.5, 0.65, 0.6130859375], "b")
    row["last"] = (row["deriv"][-1] - row["gradient"][-1]) * n
    row["weak"] = (row["value"] - row["mean"]) * n * n
    return row


def joins():
    # m=4 ready cells. Invert the probability only for these diagnostic drives.
    rows = []
    for k in range(1, 8):
        prob = k / 8
        left, right = -8.0, 8.0
        for _ in range(74):
            v = (left + right) / 2
            f = float(g.prices(torch.tensor(0.65 - v, dtype=torch.double))[1])
            if f < prob:
                left = v
            else:
                right = v
        fn = lambda u: g.graph(8, torch.tensor([0.5, u, 0.29], dtype=torch.double), "mixed").item()
        v = (left + right) / 2
        h = 1.0e-6
        row = check(8, [0.5, v, 0.29], "mixed")
        lo = (fn(v) - fn(v - h)) / h
        hi = (fn(v + h) - fn(v)) / h
        row.update(back=lo, forward=hi, p=prob)
        rows.append(row)
    return rows


def study():
    cases = []
    for n in [2, 4, 16, 64, 256]:
        for t in range(1, 6):
            a = [0.5] + [e.sim.drive(i) for i in range(t)]
            for kind in ["b", "mixed"]:
                cases.append(check(n, a, kind))
            if n == 2 or n == 4:
                a[-1] = 0.65
                cases.append(check(n, a, "b"))
    scale = [stop(2**k) for k in range(4, 21)]
    sharp = -(D_S + g.c * 7 / 16 * D_F) * g.g * g.c / 8
    # At a lattice phase of zero, Var(H)=1/4. b_1 is affine in H.
    return dict(
        cases=cases, scale=scale, sharp=sharp, quadratic=g.c**2 / 4, law=test_law(), joins=joins()
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    d = study()
    print(d["law"], d["sharp"], [(z["n"], z["last"], z["weak"]) for z in d["scale"][::4]])
    print(max(z["ad"] for z in d["cases"]), max(z["gap"] for z in d["cases"]))
    Path("renewal_group_exact.json").write_text(
        json.dumps(d, separators=(",", ":"), allow_nan=False) + "\n"
    )
