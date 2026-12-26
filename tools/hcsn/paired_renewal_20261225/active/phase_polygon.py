"""Certify invariant error polygons with exact integer and rational tests."""

from pathlib import Path
from fractions import Fraction as Fr
import hashlib
import json
import math
import subprocess
import sys
from functools import lru_cache

from mpmath import iv
import numpy as np

iv.dps = 60
Q = 10**5
K = 10**6
GRID = [
    (64, 3, -850, -735),
    (96, 4, 700, 850),
    (80, 3, -850, -735),
    (112, 4, 700, 850),
    (152, 4, 850, 870),
    (120, 4, -890, -850),
]


def normals(r):
    return np.array(
        [[r, j] for j in range(r)]
        + [[j, r] for j in range(r, -r, -1)]
        + [[-r, j] for j in range(r, 0, -1)],
        dtype=np.int64,
    ).T


def next_normal(t):
    return np.r_[t[1:], -t[0]]


def quantize(h, r):
    x, y = normals(r)
    # Uniform slack in the angular convexity constraints after rounding.
    return np.rint(Q * h).astype(np.int64) + np.rint(40 * r * np.hypot(x, y)).astype(
        np.int64
    )


def vertices(n, r, h):
    if not (
        4 <= n <= 384
        and 1 <= r <= 6
        and h.shape == (n, n, r * 4)
        and h.dtype == np.int64
        and h.min() > 0
        and h.max() <= 2_000_000_000
    ):
        raise ValueError("bad table")
    x, y = normals(r)
    if not np.all(x * next_normal(y) - y * next_normal(x) == r):
        raise ArithmeticError("fan")
    k = np.roll(h, -1, axis=2)
    u = h * next_normal(y) - k * y
    w = k * x - h * next_normal(x)
    if max(np.abs(u).max(), np.abs(w).max()) > 4_000_000_000:
        raise OverflowError
    for i, (v, a) in enumerate(zip(x, y, strict=True)):
        dot = v * u + a * w
        if not np.array_equal(dot[:, :, i], r * h[:, :, i]) or np.any(
            np.abs(dot) > r * h[:, :, i, None]
        ):
            raise ValueError("non-convex support")
    return u, w


@lru_cache(None)
def cosines(n):
    out = []
    for i in range(3 * n):
        t = iv.cos(2 * iv.pi * i / n) * K
        z = round(float(t.mid))
        if not (-K <= z <= K and z - 3 < t and t < z + 3):
            raise ArithmeticError("outward check")
        out.append(z)
    return np.array(out, dtype=np.int64)


def profile(arr, scale):
    return tuple(
        Fr(int(np.abs(t).max()) * p, scale)
        for t, p in [
            (arr, 1),
            (arr - np.roll(arr, 1, axis=0), len(arr)),
            (arr - np.roll(arr, 1, axis=1), len(arr)),
        ]
    )


def bound(n, r, lo, hi, h, checker):
    u, w = vertices(n, r, h)
    x, y = normals(r)
    V, A, B = profile(u, Q * r)
    U, C, D = profile(w, Q * r)
    payload = b"".join(a.tobytes() for a in (cosines(n), x, y, h, u, w))
    if not -1000 < lo <= hi < 1000:
        raise ValueError("milli")
    # Pure vertical support reduces to h_vertical(v,a)>=h_horizontal(a,b).
    vertical = int((h[:, :, 2 * r].min(0) - h[:, :, 0].max(1)).min())
    if vertical < 0:
        raise ArithmeticError("vertical inclusion")
    lower = []
    for endpoint in (lo, hi):
        args = [str(checker), str(n), str(r), str(endpoint)]
        p = subprocess.run(args, input=payload, stdout=subprocess.PIPE, check=True)
        out = list(map(int, p.stdout.split()))
        if len(out) != len(x):
            raise ArithmeticError("rows")
        margins = []
        for i, (xx, yy) in enumerate(zip(x, y, strict=True)):
            s, t = abs(int(xx)), abs(int(yy))
            if s == 0:
                continue
            M, L, J = profile(h[:, :, i], Q)
            grid = Fr(out[i], 3 * K * r * Q)
            rounding = (10 * M + (10 * t + 13 * s) * V + 7 * s * U) / (3 * K)
            second = 40 * (6 * M + (6 * t + 8 * s) * V + 5 * s * U) + 13 * (
                3 * L
                + 2 * J
                + (2 * t + 4 * s) * A
                + (t + 2 * s) * B
                + s * (2 * C + 2 * D)
            )
            interp = second * Fr(abs(endpoint), 24 * 1000 * n * n)
            margins.append(((grid - rounding - interp) / s, i, grid, rounding, interp))
        value, axis, gap, err, loss = min(margins)
        lower.append(
            dict(
                endpoint=endpoint,
                i=axis,
                gap=str(gap),
                trig=str(err),
                interpolation=str(loss),
                lower=str(value),
            )
        )
    delta = min(Fr(t["lower"]) for t in lower)
    if delta <= 0:
        raise ArithmeticError(("grid", n, lo, hi, float(delta), lower))
    max_u = Fr(int(h[:, :, 0].max()), Q * r)
    return dict(
        n=n,
        radius=r,
        range_milli=[lo, hi],
        vertices=8 * r,
        vertical=vertical,
        checks=2 * n**3 * (4 * r) ** 2,
        weights=hashlib.sha256(h.astype("<i8").tobytes()).hexdigest(),
        height=str(max_u),
        endpoints=lower,
        lower=str(delta),
        flux=math.ceil(max_u / delta),
        pressure=math.ceil(3 * max_u / (2 * delta)),
    )


def make(folder, n, r, lo, hi):
    base = folder / f"proposal_{n}_{r}_{lo}_{hi}.bin"
    if not base.exists():
        data = subprocess.check_output(
            [str(folder / "poly"), str(n), str(r), str(lo), str(hi)]
        )
        h = np.frombuffer(data, dtype=np.float64)
    else:
        h = np.fromfile(base, dtype=np.float64)
    h = h.reshape(n, n, r * 4)
    if not np.isfinite(h).all() or h.min() < 0 or h.max() > 1e4:
        raise ValueError("proposal")
    return quantize(h, r)


def run(folder, grid=GRID):
    results = []
    for cfg in grid:
        n, r, lo, hi = cfg
        h = make(folder, *cfg)
        ans = bound(*cfg, h, folder / "vertices")
        results.append(ans)
        print(cfg, ans["flux"], ans["pressure"], file=sys.stderr, flush=True)
    return dict(
        sources={
            f: hashlib.sha256(Path(f).read_bytes()).hexdigest()
            for f in ["phase_polygon.cc", "phase_vertices.cc", "phase_polygon.py"]
        },
        grid=results,
        scale=Q,
        cosine=K,
    )


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=1))
