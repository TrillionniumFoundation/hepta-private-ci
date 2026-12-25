"""Remove common history in two adjacent observations and use the fresh score as a coordinate."""

from fractions import Fraction as F
from functools import lru_cache
import json
import numpy as np
import nominal_bounds as nb
from nominal_flow import grid, Nominal, UNIT, MINX, MINU, TICKS, XS, TS, RATES

SHRINK = F(3, 5)
RATIOS = (F(1, 5), F(1, 4), F(2, 5), F(1, 2), F(11, 20), F(3, 5), F(4, 5))


def profile(g):
    s, c, p = grid(g).transpose(2, 0, 1)
    h = 8 * c + 6 * (p - s)
    assert (s > 0).all() and (100 * h >= -85 * s).all() and (100 * h <= 13 * s).all()
    a, y, z = Nominal(g).moments(0.1, 0.2)
    center = F(float(8 * y + 6 * (z - a)))
    assert max(abs(F(-85, 100) - center), abs(F(13, 100) - center)) < F(7, 10)

    # |b| <= .7, so a single clock increment lies in [.065,.135].
    @lru_cache(None)
    def bounds(key, k, axis):
        if not k:
            value = int(key == "s" and axis == "value")
            return [(F(value), F(value))] * 201
        bank = (s if key == "s" else h)[
            52 * k - 1 - MINU : 108 * k + 2 - MINU, 99 - MINX : 302 - MINX
        ]
        if axis == "x":
            bank = np.diff(bank, axis=1) * XS
        elif axis == "u":
            bank = np.diff(bank, axis=0) * TS
        v = np.lib.stride_tricks.sliding_window_view(bank, 2 if axis == "x" else 3, axis=1)
        return [(F(int(l), UNIT), F(int(u), UNIT)) for l, u in zip(v.min((0, 2)), v.max((0, 2)))]

    def magnitude(key, k, axis):
        return max(abs(n) for row in bounds(key, k, axis) for n in row)

    def gain(key, k, lag, now):
        def both(axis):
            a = bounds(key, k - 1, axis)
            b = bounds(key, k, axis)
            return [
                (
                    lag * l[int(lag < 0)] + now * m[int(now < 0)],
                    lag * l[int(lag >= 0)] + now * m[int(now >= 0)],
                )
                for l, m in zip(a, b)
            ]

        v = weight = F(0)
        q = bounds("h", 1, "value")
        dx = bounds("h", 1, "x")
        for h0, d, f, fx in zip(q, dx, both("value"), both("x")):
            assert d[1] < 0
            factors = [x / y for x in fx for y in d]
            v = max(v, *map(abs, factors))
            weight = max(weight, *[abs(x - u * y) for x in f for u in factors for y in h0])
        clock = (
            abs(lag) * (k - 1) * magnitude(key, k - 1, "u")
            + abs(now) * k * magnitude(key, k, "u")
            + v * magnitude("h", 1, "u")
        ) / 20
        return np.array([v, weight, clock], dtype=object)

    incoming = [gain("s", k, 1, -1) for k in range(1, TICKS + 1)]
    rest = [gain("h", k, -SHRINK, 1) for k in range(2, TICKS + 1)]
    last = gain("s", TICKS, 0, 1)
    exit_h = gain("h", TICKS, 0, 1)
    lower = min(-b for _, b in bounds("h", 1, "x"))
    size = magnitude("h", 1, "value")
    clock = magnitude("h", 1, "u") / 20

    def solve(r):
        w = r**3 * sum(t * r**i for i, t in enumerate(incoming)) + r**TICKS * last
        u = sum(t * r ** (i + 1) for i, t in enumerate(rest)) + SHRINK * r**TICKS * exit_h
        rec = dict(
            retain=float(r), fresh=list(map(nb.ceiling, w)), innovation=list(map(nb.ceiling, u))
        )
        if w[1] >= 1:
            return dict(**rec, failed="renewal")
        gap = 1 - u[0] - u[1] * w[0] / (1 - w[1])
        rec.update(gap_lower=-nb.ceiling(-gap))
        if gap <= 0:
            return dict(**rec, failed="innovation")
        y = (1 + r * SHRINK) * F(27, 13) * nb.cosh_square(F(7, 10))
        v = (y + u[2] + u[1] * w[2] / (1 - w[1])) / gap
        a = (w[0] * v + w[2]) / (1 - w[1])
        x = (v + size * a + clock) / ((1 - r) * lower)
        return dict(
            **rec,
            fresh_score_upper=nb.ceiling(v),
            drive_upper=nb.ceiling((x + F(15, 1000)) / F(85, 1000))
        )

    return dict(
        growth=g, factor=float(SHRINK), lower=-nb.ceiling(-lower), cases=[solve(r) for r in RATIOS]
    )


if __name__ == "__main__":
    print(json.dumps([profile(g) for g in RATES], indent=2, allow_nan=False))
