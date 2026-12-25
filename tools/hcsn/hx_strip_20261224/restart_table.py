"""Hermite table over both price channels; rounded knots verified against analytic intervals."""

import argparse
import json
from pathlib import Path
from fractions import Fraction as F
from curve_box import K, Q
from restart_box import Contract, hull

UNIT = 1 << 32
SCALE = 64
N = 96


def rounded(t):
    a = (t.l * UNIT + K // 2) // K
    b = (t.h * UNIT + K // 2) // K
    assert a == b and abs(a) < 1 << 34
    return a


def run():
    source = Contract()
    ctrl = []
    for i in range(N + 1):
        c, p = source.channel(Q(i - 32, SCALE))
        ctrl.append([rounded(u) for u in (c.v[0], p.v[0], c.v[1], p.v[1])])
    assert ctrl[32][:2] == [0, 0]
    bounds = hull(128)
    s = F(1, SCALE)
    limit = F(1, 2 * UNIT)
    result = []
    for items in bounds:
        m = F(items[3].norm(), K)
        # Standard endpoint values and slopes; basis is in normalized segment coordinates.
        diff = m * s**3 * (F(1, 3) + F(2, 27)) + limit * (1 + s / 4)
        jac = m * s**2 * F(5, 4) + limit * (3 / s + 2)
        result.append(
            dict(
                third=float(m),
                value=float(diff),
                slope=float(jac),
                low=float(F(items[1].l, K) - jac),
                high=float(F(items[1].h, K) + jac),
            )
        )
    return dict(unit=UNIT, n=N, origin=-0.5, scale=SCALE, table=ctrl, errors=result)


if __name__ == "__main__":
    ar = argparse.ArgumentParser()
    ar.add_argument("--save", action="store_true")
    args = ar.parse_args()
    doc = run()
    print(doc["errors"])
    f = Path("restart_table.json")
    if args.save:
        f.write_text(json.dumps(doc, allow_nan=False, separators=(",", ":")) + "\n")
    else:
        assert json.loads(f.read_text()) == doc
