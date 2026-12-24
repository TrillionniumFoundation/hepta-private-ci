"""Piecewise rational bounds, treating the deployed spline controls as exact data."""

from fractions import Fraction as Q
import json
from math import cosh

import numpy as np
from killed import Killed, spatial
from roll_cell import N, RATE, evaluate, table


def envelope(ctrl, tight=False):
    f, h = [list(map(Q, col.tolist())) for col in ctrl[:, :2].T]

    def limits(y, i):
        a, b, c = y[i : i + 3]
        left = Q(0) if i == 0 else Q(-1, 2)
        right = Q(0) if i == N else Q(1, 2)

        if tight:
            left = max(left, Q(-901, 10000) * RATE + N // 2 - i)
            right = min(right, Q(901, 10000) * RATE + N // 2 - i)
            if left > right:
                return

        def point(r):
            p = Q(1, 2) - r
            q = Q(1, 2) + r
            return b + (p * p * (a - b) + q * q * (c - b)) / 2, RATE * (p * (a - b) + q * (b - c))

        yl, dl = point(left)
        yr, dr = point(right)
        assert min(dl, dr) > 0
        return yr, yl, min(dl, dr), max(dl, dr)

    rows = []
    for i in range(N + 1):
        low = limits(f, i)
        if low is None:
            continue
        f0, f1, d0, d1 = low
        h0, h1, e0, e1 = limits(h, i)
        assert f0 > 0 and h1 < 0
        rows.append(
            [f0, f1, h0, h1, d0, d1, e0, e1, f1 - d1 * h0 / e0, d1 / e0, 1 / (f0 * e0 / d1 - h1)]
        )
    keys = "Fmin Fmax Hmin Hmax min_neg_Fx max_neg_Fx min_neg_Hx max_neg_Hx gmax rmax ratio".split()
    stats = [(min if j in (0, 2, 4, 6) else max)(z) for j, z in enumerate(zip(*rows))]
    # The same outward-rounded constants apply to both precisions.
    assert stats[1] < Q(294, 1000) and stats[2] > Q(-764, 1000)
    assert stats[5] < Q(484, 100) and stats[6] > Q(192, 100) and stats[7] < Q(293, 100)
    assert stats[8] < Q(723, 1000) and stats[9] < Q(188, 100)
    if tight:
        assert stats[1] < Q(1, 4) and stats[2] > Q(-744, 1000) and stats[3] < Q(-253, 1000)
        assert stats[5] < Q(432, 100) and stats[6] > Q(208, 100)
        assert stats[8] < Q(664, 1000) and stats[9] < Q(164, 100) and stats[10] < Q(248, 100)
        # Static center computed from the real spline, not the sampled rest trajectory.
        i = N // 2 + 1
        mean = lambda x: (x[i - 1] + 6 * x[i] + x[i + 1]) / 8
        center = mean(h) / (1 + 2 * mean(f))
        assert Q(-477, 1000) < center < Q(-475, 1000)
    return {k: float(v) for k, v in zip(keys, stats)}


def dual(depth=9):
    # (a,b) selects u, v or their sum. d tracks independent unit perturbations.
    rows = [(Q(a), Q(b), Q(0)) for a, b in ((1, 0), (0, 1), (1, 1))]
    for _ in range(depth):
        rows = [
            (-g * b, a - g * b, d + g * abs(b)) for a, b, d in rows for g in (Q(0), Q(664, 1000))
        ]

    def polar(a, b):
        return max(abs(a), abs(b), abs(a - b))

    assert all(polar(a, b) < 1 for a, b, d in rows)
    factor = max(d / (1 - polar(a, b)) for a, b, d in rows)
    return float(factor)


def tighter():
    f, df, dh, h = 0.25, 4.32, 2.93, 0.744
    w = 0.45 + 0.345
    jac = max(0.35 + 0.65 * (0.015 * dh + w * h), 0.345 / 0.45, (0.015 * df + w * f) / 0.345)
    target = 1.35 / 0.65 * cosh(0.34) ** 2
    factor = dual()
    memory = factor * 2.48 * target
    distance = (target + h * memory) / (0.5625 * 2.08)
    direct = max(0.65 * dh, df / 0.345) * 0.085 / (1 - jac)
    return dict(
        forward_contraction=jac,
        drive_to_path=direct,
        dual=factor,
        path_to_queue=memory,
        path_to_distance=distance,
        path_to_drive_over_cosh2=(distance + 0.015) / 0.085,
    )


def constants():
    # derivative estimates use conservative rational hulls, never a sampled maximum
    f, h, df, dh, g = 0.294, 0.764, 4.84, 2.93, 0.723
    rho = 0.35
    w = 0.40 + 0.34
    jac = max(rho + (1 - rho) * (0.015 * dh + w * h), 0.34 / 0.40, (0.015 * df + w * f) / 0.34)
    interval = 1 - (1 - g) ** 2
    target = (1 + rho) / (1 - rho) * cosh(h) ** 2
    memory = 2 * target * 1.88 / (1 - interval)
    distance = (target + h * memory) / ((1 - 2 * f) * 1.92)
    direct = max((1 - rho) * dh, df / 0.34) * 0.085 / (1 - jac)
    return dict(
        forward_contraction=jac,
        inverse_two_steps=interval,
        drive_to_path=direct,
        path_to_queue=memory,
        path_to_distance=distance,
        path_to_drive_over_cosh2=(distance + 0.015) / 0.085,
    )


def compare():
    op = Killed()
    knots = table()

    def values(x):
        s, c, p = op.moments(0.1, x).T
        return np.stack([1 - s, 8 * c + 6 * (p - s), c, p], 1)

    x = np.linspace(0.1, 0.3, 8193)
    eps = 1e-4
    deriv = (
        values(x - 2 * eps) - 8 * values(x - eps) + 8 * values(x + eps) - values(x + 2 * eps)
    ) / (12 * eps)
    e = abs(evaluate(knots, x) - values(x)).max(0)
    d = abs(evaluate(knots, x, True) - deriv).max(0)
    anchors = np.linspace(0.1, 0.3, 17)
    integrals = np.max([abs(op.moments(0.1, z) - spatial(op, 0.1, z)) for z in anchors], axis=0)
    assert max(e) < 3e-7 and max(d) < 3e-6 and max(integrals) < 1e-10
    return dict(spatial=integrals.tolist(), value=e.tolist(), slope=d.tolist())


def report():
    return dict(
        float64=envelope(table()),
        float32=envelope(table().astype("float32")),
        bounds=constants(),
        inner_64=envelope(table(), True),
        inner_32=envelope(table().astype("float32"), True),
        reachable=tighter(),
        numeric=compare(),
    )


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, allow_nan=False))
