"""Independent angular sampling and high precision scalar maximizations on public cases."""

import hashlib
import json
from pathlib import Path

import mpmath as mp
import numpy as np

import cap


def exact(row):
    ux, uy, gx, gy, d = map(mp.mpf, map(int, row))
    a = mp.sqrt(ux * ux + uy * uy)
    ell = mp.sqrt(gx * gx + gy * gy)
    k = ux * gx + uy * gy
    c = mp.mpf(2601) / 16
    if not ell:
        return mp.mpf(0)
    if not d:
        return max(mp.mpf(0), c / (c + a * a) - c / (c + a * a + ell * ell + 2 * k))

    def clamp(t):
        return min(1, max(-1, t))

    angle = mp.acos(clamp(k / (ell * a))) if a else 0

    def f(r):
        if a * r:
            arc = mp.acos(clamp((r * r + a * a - d * d) / (2 * r * a)))
        else:
            arc = mp.pi
        distance = r * r + ell * ell + 2 * r * ell * mp.cos(max(0, angle - arc))
        return c / (c + r * r) - c / (c + distance)

    left = max(0, a - d)
    right = mp.sqrt(max(0, a * a + d * d + 2 * d * k / ell))
    top = max(f(left), f(right), mp.mpf(0))
    if left == right:
        return top
    for _ in range(138):
        x = (2 * left + right) / 3
        y = (2 * right + left) / 3
        one, two = f(x), f(y)
        top = max(top, one, two)
        if one < two:
            left = x
        else:
            right = y
    return top


def check():
    rng = np.random.default_rng(8476)
    data = rng.integers(-120, 121, size=(4096, 5), dtype=np.int64)
    data[:, -1] = rng.integers(0, 256, len(data))
    data[:128, :2] = 0
    data[128:256, 2:4] = 0
    data[256:384, 4] = 0
    data[384:512, 2:4] = data[384:512, :2]
    data[512:640, 2:4] = -data[512:640, :2]
    data[640:768, :2] = [30, 40]
    data[640:768, 4] = 50
    data[768:896, :2] = [100, 0]
    data[768:896, 2:4] = [-100, 0]
    u, g, d = data[:, :2], data[:, 2:4], data[:, 4]
    a2 = (u * u).sum(1)
    l2 = (g * g).sum(1)
    k = (u * g).sum(1)
    lo, hi = cap.cap(a2, l2, k, d)
    assert np.all((lo >= 0) & (lo <= hi) & (hi <= 1))
    x = np.arange(512) * 2 * np.pi / 512
    points = np.column_stack((np.cos(x), np.sin(x)))
    advantage = 0
    for b in range(0, len(data), 64):
        span = slice(b, b + 64)
        for t in np.linspace(0, 1, 17):
            z = u[span, None, :] + d[span, None, None] * points[None] * t
            v = z + g[span, None, :]
            difference = cap.A / (cap.A + np.sum(z * z, 2)) - cap.A / (
                cap.A + np.sum(v * v, 2)
            )
            advantage = max(advantage, float((difference - hi[span, None]).max()))
    mp.mp.dps = 60
    subset = np.r_[
        np.arange(0, 896, 13), rng.choice(np.arange(896, len(data)), 59, replace=False)
    ]
    result = np.array([float(exact(data[i])) for i in subset])
    gap = float(np.max(np.maximum(lo[subset] - result, result - hi[subset])))
    width = float(np.max(hi - lo))
    print(advantage, gap, width, flush=True)
    if max(advantage, gap, width) > 1e-9:
        raise ArithmeticError("angular check")
    return {
        "cases": len(data),
        "angles": len(x),
        "radii": 17,
        "scan_violation": advantage,
        "high_precision": len(subset),
        "digits": mp.mp.dps,
        "mp_gap": gap,
        "max_width": width,
        "sources": {
            f.name: hashlib.sha256(f.read_bytes()).hexdigest()
            for f in (Path(cap.__file__), Path(__file__))
        },
    }


if __name__ == "__main__":
    report = check()
    with Path(__file__).with_name("checks_v1.json").open("x") as f:
        print(json.dumps(report, sort_keys=True, indent=2), file=f)
