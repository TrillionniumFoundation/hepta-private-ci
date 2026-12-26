"""Independent exact terminal certificates and finite directional tests."""

import hashlib
import json
from pathlib import Path

import numpy as np

import certificate as cert
import contracts as c
import exact_budget as eb
import pooled as p

HERE = Path(__file__).resolve().parent


def spot(rng):
    n = np.array([3, 3, 3, 3])
    a = rng.dirichlet(np.ones(4), size=4)
    u = np.zeros((4, 4, 9))
    u[:, :, 0] = 0.05
    u[:, :, 1] = np.array([0.20, 0.15, 0.10, 0.08])[:, None]
    v = rng.uniform(-0.3, 0.3, u.shape)
    base = p.solve(n, a, u)
    cert.bound(base.report(), a.tolist(), u.tolist())
    ds = []
    for sign in (-1, 1):
        other = p.solve(n, a, u + sign * 1e-6 * v)
        np.testing.assert_array_equal(other.mix(), base.mix())
        ds.append(other.value)
    gap = (ds[1] - ds[0]) / 2e-6 - np.sum(v * base.derivative)
    if abs(gap) > 1e-9:
        raise ArithmeticError("tangent")
    return abs(float(gap))


def example():
    # One single purchase can be divided by fair mixing between two identical roots.
    n = np.array([1, 1, 0, 0])
    a = np.full((4, 4), 0.25)
    u = np.zeros((4, 4, 9))
    u[:, :, 1] = 0.2
    u[:, :, 2:5] = 0.24
    m = p.solve(n, a, u)
    rec = m.report()
    cert.bound(rec, a.tolist(), u.tolist())
    if len(m.tickets) != 2 or abs(m.value - 0.0819) > 1e-10:
        raise ArithmeticError("fairness")
    if not (m.histograms @ eb.COST <= 1).all():
        raise ArithmeticError("overcommitment")
    return rec


def test():
    rng = np.random.default_rng(122607)
    directions = [spot(rng) for _ in range(12)]
    maximum = 0
    sizes = []
    active = []
    tiny = 0
    for i in range(192):
        n = rng.integers(1, 2000, size=4)
        if i % 4 == 0:
            n[: 1 + (i // 4) % 3] = 0
        a = rng.dirichlet(np.ones(4), size=4)
        q = rng.uniform(0.025, 1, (4, 4, 4))
        u = c.fixed_moments(q)
        if i % 3 == 1:
            u = rng.uniform(-0.013, 0.247, (4, 4, 9))
        if i % 3 == 2:
            u = u.round(2)
        cap = int(rng.integers(0, 2 * n.sum() + 1))
        m = p.solve(n, a, u, cap)
        _, g, _ = cert.bound(m.report(), a.tolist(), u.tolist())
        if g > 1 / 10**9:
            raise ArithmeticError("gap")
        sizes.append(m.width)
        active.append(len(m.tickets))
        maximum = max(maximum, float(g))
        tiny += int(g == 0)
    return {
        "case_count": len(active),
        "paths": c.verify(),
        "example": example(),
        "gap": maximum,
        "zero": tiny,
        "width": max(sizes),
        "support": max(active),
        "directions": directions,
        "code": {
            f.name: hashlib.sha256(f.read_bytes()).hexdigest()
            for f in [Path(__file__), *(Path(m.__file__) for m in (cert, eb, c, p))]
        },
    }


if __name__ == "__main__":
    d = test()
    print({k: v for k, v in d.items() if k not in ("code", "example", "directions")})
    target = HERE / "pooled_v1.json"
    if target.exists():
        if json.loads(target.read_text()) != d:
            raise ArithmeticError("changed results")
    else:
        with target.open("x") as f:
            print(json.dumps(d, indent=2, sort_keys=True), file=f)
