"""Independent pointwise and small-grid checks on the angular proof."""

from pathlib import Path
import sys
import subprocess
import json
import hashlib
from itertools import product
from fractions import Fraction

import numpy as np

from phase_polygon import GRID, Q, K, normals, make, vertices, cosines, bound


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sample(n, r, lo, hi, h, ref, rng):
    normals_array = normals(r).T.astype(np.float64)
    second = np.concatenate([normals_array[1:], -normals_array[:1]])
    pair = np.stack([normals_array, second], 1)
    inv = np.linalg.inv(pair)
    p = h / Q

    def at(v, a):
        i, j = (v * n).astype(int), (a * n).astype(int)
        x, y = v * n - i, a * n - j
        return sum(
            (x if u else 1 - x)[:, None]
            * (y if w else 1 - y)[:, None]
            * p[(i + u) % n, (j + w) % n]
            for u, w in product(range(2), repeat=2)
        )

    # Compute vertices from two-equation systems, evaluate actual sines.
    minimum, err = 1e6, 0.0
    for _ in range(12):
        v, a, b = rng.random((3, 512))
        rho = rng.uniform(lo, hi, 512) / 1000
        d = (
            1
            + rho
            * (
                np.cos(2 * np.pi * v)
                + np.cos(2 * np.pi * (v + a))
                + np.cos(2 * np.pi * (v + a + b))
            )
            / 3
        )
        f = -2 * rho * np.sin(np.pi * v) * np.sin(np.pi * (v + 2 * a + 2 * b)) / 3
        l = f - 2 * rho * np.sin(np.pi * v) * np.sin(np.pi * (v + 2 * a)) / 3
        prev = at(a, b)
        cur = at(v, a)
        rhs = np.stack([prev, np.roll(prev, -1, 1)], 2)
        xy = np.einsum("kij,bkj->bki", inv, rhs)
        err = max(err, float((np.abs(xy @ normals_array.T) - prev[:, None, :]).max()))
        x, y = xy.transpose(2, 0, 1)
        nx, ny = normals_array.T
        j = l[:, None] * x + f[:, None] * y
        free = (
            nx[None, None, :] * (-j[:, :, None])
            + d[:, None, None] * ny[None, None, :] * x[:, :, None]
        )
        margin = cur * d[:, None] - np.abs(free).max(1)
        mask = nx != 0
        assert margin.min() >= -1e-9
        minimum = min(minimum, float((margin[:, mask] / np.abs(nx[mask])).min()))
    assert err <= 1e-9 and minimum >= float(Fraction(ref["lower"])) - 1e-9
    return dict(triples=6144, max_excess=err, min_slack=minimum)


def check_integer(folder):
    # An intentionally coarse grid. Compare every integer extremum to Python integers.
    n, r, rho = 8, 3, -817
    h = make(folder, n, r, rho, -790)
    u, w = vertices(n, r, h)
    x, y = normals(r)
    co = cosines(n)
    blocks = (co, x, y, h, u, w)
    blob = b"".join(t.tobytes() for t in blocks)
    cmd = [str(folder / "vertices"), str(n), str(r), str(rho)]
    got = list(map(int, subprocess.check_output(cmd, input=blob).split()))
    exact = [10**30] * len(got)
    co, x, y, h0, u, w = [t.tolist() for t in blocks]

    def trunc(z):
        return z // 1000 if z >= 0 else -((-z) // 1000)

    for v, a, b in product(range(n), repeat=3):
        s = co[v] + co[v + a] + co[v + a + b]
        l = co[v + a] + co[v + a + b] - co[a] - co[a + b]
        f = co[v + a + b] - co[a + b]
        d = 3 * K + trunc(rho * s)
        for j in range(4 * r):
            e1, e2 = u[a][b][j], w[a][b][j]
            dp = trunc(rho * l) * e1 + trunc(rho * f) * e2
            for i in range(4 * r):
                lim = r * h0[v][a][i] * d - abs(d * e1 * y[i] - x[i] * dp)
                exact[i] = min(exact[i], lim)
    assert exact == got
    bad = []
    for raw in [blob[:-1], blob + b"0"]:
        p = subprocess.run(cmd, input=raw, capture_output=True)
        assert p.returncode != 0
        bad.append("invalid length")
    for t in [np.zeros_like(h), np.full_like(h, Q), -h, h.transpose(1, 0, 2)]:
        try:
            bound(n, r, rho, -790, t, folder / "vertices")
        except (ArithmeticError, ValueError) as e:
            bad.append(type(e).__name__)
        else:
            raise AssertionError("accepted")
    return dict(axes=got, comparisons=n**3 * (4 * r) ** 2, rejected=bad)


def run(folder):
    rng = np.random.default_rng(27831)
    result = json.loads(Path("phase_polygon.json").read_text())
    assert all(sha(k) == v for k, v in result["sources"].items())
    out = []
    for cfg, ref in zip(GRID, result["grid"], strict=True):
        h = make(folder, *cfg)
        assert hashlib.sha256(h.astype("<i8").tobytes()).hexdigest() == ref["weights"]
        out.append(sample(*cfg, h, ref, rng))
    return dict(
        certificates=sha("phase_polygon.json"),
        code=sha(__file__),
        seed=27831,
        continuous=out,
        integer=check_integer(folder),
    )


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=1))
