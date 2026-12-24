"""Cover the exact reissue law and bound its spline error for arbitrary horizons."""

import argparse
from fractions import Fraction as R
from functools import lru_cache
import json
from pathlib import Path

import numpy as np

from curve_box import Curve, K, Box, span, Q
from roll_cell import compact, table


def outward(n):
    return float(np.nextafter(n / K, np.inf))


def maxrange(x):
    return Box(-x.h, x.h)


def rest(f, h):
    return f / (1 + 2 * f), h / (1 + 2 * f)


def envelope(row, radius, third):
    v, d, s, _ = row.v
    m = maxrange(third)
    w = maxrange(radius)
    return v + d * w + s * w * w / 2 + m * w * w * w / 6, d + s * w + m * w * w / 2


def constraints(rows):
    f, h, df, dh = map(list, zip(*rows))
    g = [u - v * a / b for u, v, a, b in rows]
    ratio = [1 / (u * b / a - v) for u, v, a, b in rows]
    v = [
        min(a.l for a in f),
        max(a.h for a in f),
        min(a.l for a in h),
        max(a.h for a in h),
        min(a.l for a in df),
        max(a.h for a in df),
        min(a.l for a in dh),
        max(a.h for a in dh),
        max(a.h for a in g),
        max(a.h for a in ratio),
    ]
    lower = {0: 0, 2: -744, 4: 0, 6: 2080}
    upper = {1: 250, 3: -253, 5: 4320, 7: 2930, 8: 664, 9: 2480}
    worst = [float(z / K) for z in v]
    assert all(1000 * v[i] > z * K for i, z in lower.items()) and all(
        1000 * v[i] < z * K for i, z in upper.items()
    ), worst
    return worst


def pieces(ctrl):
    scale = 5 * (len(ctrl) - 3)
    data = [[Q(float(a)) for a in row] for row in ctrl]
    for left, center, right in zip(data, data[1:], data[2:]):
        yield [
            ((a + 6 * b + c) / 8, (c - a) * scale / 2, (c - 2 * b + a) * (scale**2))
            for a, b, c in zip(left, center, right)
        ]


def oracle():
    law = Curve()

    @lru_cache(maxsize=None)
    def exact(x):
        return law.moments(Q(x))

    # The 1,024 boxes cover the whole interval. Wider representations use
    # the maximum of third-derivative bounds over all intersected boxes.
    cover = []
    for i in range(1024):
        lo = Q(512 + i, 5120)
        hi = Q(513 + i, 5120)
        cover.append([z.v[3].norm() for z in law.moments(span(lo, hi))])

    def at(n, i):
        s = 1024 // n
        l = max(0, (i * s) - ((s + 1) // 2))
        r = min(1024, i * s + ((s + 1) // 2))
        M = [Box(0, max(m)) for m in zip(*cover[l:r])]
        x = R(1, 10) + R(i, 5 * n)
        return x, exact(x), M

    tight = []
    second = [0, 0]
    for i in range(1025):
        x, v, M = at(1024, i)
        if abs(x - R(1, 5)) <= R(901, 10000) + R(1, 10240):
            (f, fx), (h, hx) = [envelope(p, Q(1, 10240), m) for p, m in zip(v[:2], M)]
            for j in (0, 1):
                second[j] = max(second[j], v[j].v[2].norm() + (-(-M[j].h // 10240)))
            tight.append((f, h, -fx, -hx))
    a, b, *_ = exact(R(1, 5))
    q, c = rest(a.v[0], b.v[0])
    assert -477 * K < 1000 * c.l <= 1000 * c.h < -475 * K
    doc = dict(
        B=[law.B.l, law.B.h],
        weight=[law.w.l, law.w.h],
        unit=K,
        center=[c.l, c.h],
        exact=constraints(tight),
        second=[-(-z // K) for z in second],
        third=[outward(max(x)) for x in zip(*cover)],
    )
    return at, q, c, doc


def sensitivity(p, values, slopes, dc, second):
    """Infinity operator error on complete signal paths. All inputs here are scaled by K."""
    f, h = map(lambda a: R(a, K), values[:2])
    fp, hp = map(lambda a: R(a, K), slopes[:2])
    dx = R(".015") * p / K
    da = R(".795") * p / K
    df = f + R("4.32") * dx
    dh = h + R("2.93") * dx
    dr = R(".52") * (dh + R(".744") * da + R(dc, K))

    def active(error, curvature, bound):
        return error + curvature * dx + bound * da

    dj = active(fp, second[0], R("4.32"))
    db = R(".65") * active(hp, second[1], R("2.93")) + dr * R("2.93")
    dw = R(".65") * dh + dr * R(".744")
    pert = max(R(".015") * db + R(".795") * dw, (R(".015") * dj + R(".795") * df) / R(".345"))
    feed = R(".085") * max(db, dj / R(".345"))
    assert pert < R(7, 30)
    total = (R("4.57") * pert + feed) / (R(7, 30) - pert)
    return [outward(-(-(x * K).numerator // (x * K).denominator)) for x in (pert, feed, total)]


def bound(ctrl, at, q, c, second):
    n = len(ctrl) - 3
    h = Q(1, 10 * n)
    values = [0] * 4
    slopes = [0] * 4
    rows = []
    for i, poly in enumerate(pieces(ctrl)):
        x, center, third = at(n, i)
        for j, ((v, d, s), f, m) in enumerate(zip(poly, center, third)):
            delta = [Box(0, (a - b).norm()) for a, b in zip((v, d, s), f.v)]
            v0, d0, s0 = delta
            values[j] = max(values[j], (v0 + h * d0 + s0 * h * h / 2 + m * h * h * h / 6).h)
            slopes[j] = max(slopes[j], (d0 + h * s0 + m * h * h / 2).h)
        if i == n // 2:
            q0, c0 = rest(poly[0][0], poly[1][0])
        if abs(x - R(1, 5)) <= R(901, 10000) + R(1, 10 * n):
            # The sign of the slope follows from the endpoint hull.
            left = max(R(-1, 10 * n), R(1099, 10000) - x)
            right = min(R(1, 10 * n), R(2901, 10000) - x)

            def bounds(v, d, s):
                dx = -(d + s * span(Q(left), Q(right)))
                assert dx.l > 0

                def val(t):
                    return v + d * t + s * t * t / 2

                return span(val(Q(right)), val(Q(left))), dx

            f, df = bounds(*poly[0])
            u, du = bounds(*poly[1])
            rows.append((f, u, df, du))
    # Both the compact and the original maps preserve the same state domain.
    assert min(z[0].l for z in rows) > 0 and max(z[0].h for z in rows) * 4 < K
    assert (
        min(z[1].l for z in rows) * 1000 > -744 * K and max(z[1].h for z in rows) * 1000 < -253 * K
    )
    assert -477 * K < 1000 * c0.l <= 1000 * c0.h < -475 * K
    dq, dc = (q0 - q).norm(), (c0 - c).norm()
    e = max(R(1000 * values[0], 345), R(65 * (values[1] + dc), 100))
    path = max(R(1000 * dq, 345), e * R(30, 7))
    return dict(
        value=list(map(outward, values)),
        slope=list(map(outward, slopes)),
        jacobian=sensitivity(path, values, slopes, dc, second),
        rest=[outward(dq), outward(dc)],
        path=outward(-(-path.numerator // path.denominator)),
    )


def run():
    at, q, c, base = oracle()
    print("exact reachable", base["exact"], "third", base["third"], flush=True)
    data = {}
    for adjust, n in [(False, 1024)] + [(True, k) for k in (64, 128, 256, 1024)]:
        for dtype in [np.float64, np.float32]:
            ctrl = compact(n, dtype, adjust)
            if not adjust:
                assert np.array_equal(ctrl, table().astype(dtype))
            name = f"{'corrected' if adjust else 'current'}_{n}_{ctrl.dtype.itemsize*8}"
            row = bound(ctrl, at, q, c, base["second"])
            print(
                name,
                row["value"][:2],
                row["slope"][:2],
                row["path"],
                row["jacobian"][-1],
                flush=True,
            )
            data[name] = row
    return dict(profile=base, results=data)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--save", type=Path)
    args = p.parse_args()
    doc = run()
    if args.save:
        args.save.write_text(json.dumps(doc, indent=2, allow_nan=False) + "\n")
    else:
        old = json.loads(Path("curve_boxes.json").read_text())
        assert old["profile"] == doc["profile"]
        for k, r in doc["results"].items():
            for item in ("value", "slope", "path", "rest", "jacobian"):
                assert np.allclose(r[item], old["results"][k][item], rtol=1e-4, atol=1e-11)
