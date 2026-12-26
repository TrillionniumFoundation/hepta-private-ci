"""Generate the HIA clock/price tables with interval enclosures and sharp grid checks."""

import math, json
from hashlib import sha256
from pathlib import Path
from mpmath import iv
import numpy as np
from rate_bounds import I, Jet, barrier
from count_native_src import N, FB, Q, B, GRID, TOL, OFFSET, SIZE

MU, SIG = I(".8"), I(".45")
INV = 1 / iv.sqrt(2 * iv.pi)
COEFF = [1 / I(math.factorial(i) * (2 * i + 1)) for i in range(80)]
TAIL = I([-1, 1]) * I(5) ** 80 / math.factorial(80)


def peak(i):
    if i == 0:
        return I(0)
    s = I(i) / N
    r = iv.sqrt(s)
    w = MU * r / SIG
    v = -w * w / 2
    assert abs(v) < 5
    acc = I(0)
    for c in COEFF[::-1]:
        acc = acc * v + c
    d = (acc + TAIL) * w * INV
    return MU * s * (I(".5") + d) + SIG * r * iv.exp(v) * INV + SIG**2 / MU * d


def value(t):
    return barrier(Jet(I(".081") + I(".018") * t)).x


def rounded(x):
    candidate = round(float(x.mid))
    assert abs(x - candidate) < I(".5")
    return candidate


def collisions(table, normal):
    # Fix both previous speeds at one. Recheck each candidate with interval arithmetic.
    approx = np.asarray([float(v.mid) for v in table])
    k = np.arange(N + 1)
    t = (
        approx[k] + approx[N + k] - approx[N] + approx[2 * N + k] - approx[2 * N]
    ) / float(normal.mid)
    grid = np.array([float(value(I(i) / 128).mid) for i in range(129)])
    est = np.interp(t, np.linspace(0.0, 1.0, 129), grid)
    rows = []
    for bits in range(FB):
        a = np.rint(2**bits * est)
        for i in np.flatnonzero(a[:-1] == a[1:]):
            pair = []
            for x in [int(i), int(i + 1)]:
                flux = (
                    table[x] + table[N + x] - table[N] + table[2 * N + x] - table[2 * N]
                ) / normal
                pair.append(rounded(value(flux) * 2**bits))
            if pair[0] == pair[1]:
                rows.append([bits, int(i), int(i + 1), pair[0]])
                break
        else:
            raise ArithmeticError(("collision", bits))
    return rows


def run():
    raw = [peak(i) for i in range(3 * N + 1)]
    normal = 3 * raw[N]
    nodes = [rounded(z * Q / normal) for z in raw]
    assert (
        len(nodes) == OFFSET
        and nodes[0] == 0
        and all(i < j for i, j in zip(nodes, nodes[1:]))
    )
    price = [rounded(Q * value(I(i) / 2**GRID)) for i in range(2**GRID + 1)]
    assert all(i < j for i, j in zip(price, price[1:]))
    table = np.array(nodes + price + [price[-1]], dtype="<i8")
    assert table.shape == (SIZE,) and table.min() == 0 and table.max() < 2 * Q
    # Relative derivative bound from the unit maturity proof in PACK_ZH.
    slope = barrier(Jet(I(".09"), I(".009"))).dx
    lo = I(".03365")
    hi = I(".0356")
    assert slope * iv.exp(I("-.027")) > lo and slope * iv.exp(I(".027")) < hi
    spacing = 2 * lo * MU / (N * raw[N])
    # At most 5 rounded nonzero terms, one node rounding, one interpolation rounding.
    price_error = 2 * hi * I("2.5") + 1 + Q * 4 * I(".027") * hi / (8 * 2 ** (2 * GRID))
    assert price_error < 6
    assert TOL >= 2 ** (B - FB - 1) + price_error
    assert spacing * Q > 2 * (TOL + price_error)
    assert price[0] > 6 and price[-1] + 6 < (1 << 16) * (1 << (B - FB))
    gap = spacing * 2**FB
    sources = {
        p: sha256(Path(p).read_bytes()).hexdigest()
        for p in [
            "count_native_src.py",
            "count_native_table.py",
            "../rate_bounds.py",
            "PACK_ZH.md",
            "NATIVE_COUNT_PLAN.md",
        ]
    }
    return dict(
        source=sources,
        table=table.tolist(),
        bytes=table.nbytes,
        digest=sha256(table.tobytes()).hexdigest(),
        slope=float(slope.mid),
        spacing_words=float(gap.a),
        error_q30=float(price_error.b),
        period_value=float(raw[N].mid),
        collisions=collisions(raw, normal),
    )


if __name__ == "__main__":
    print(json.dumps(run(), separators=(",", ":"), allow_nan=False))
