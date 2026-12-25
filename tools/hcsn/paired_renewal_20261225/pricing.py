"""Freeze a monotone Hermite table from the main branch's Eq. 12 / A7 oracle."""

import json
from pathlib import Path
import sys

import mpmath as mp

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "boundary_channels_20261221")
)
from validate import oracle


def contract(x):
    profile = list(map(mp.mpf, ".08 .02 .6 .27 .09 1 .23 .01 1".split()))
    b, e, f, g, d = oracle(profile + [x])
    if abs((1 - d) / (1 - profile[2] * b) - g) > mp.mpf("1e-40"):
        raise ArithmeticError("par debt identity")
    return b, e / b, g * (2 - g)


def jet(x):
    b, a, p = contract(x)
    return a, p, *(mp.diff(lambda s: contract(s)[j], x) for j in (1, 2))


def make():
    with mp.workdps(60):
        step, intervals = mp.mpf(1) / 200, 60
        b = contract(0)[0]
        grid = [jet(i * step) for i in range(intervals + 1)]
        if max(map(abs, (grid[0][0], grid[0][1] - 1, *grid[0][2:]))) > mp.mpf("1e-44"):
            raise ArithmeticError("contact")
        grid[0] = (0, 1, 0, 0)
        if grid[-1][0] <= grid[-1][1] or not 0 < 0.6 * b < 1:
            raise ArithmeticError("contract endpoint")
        pieces = []
        for left, right in zip(grid, grid[1:]):
            row = []
            for j, sign in [(0, 1), (1, -1)]:
                delta = right[j] - left[j]
                l, r = step * left[2 + j], step * right[2 + j]
                # Quadratic Bernstein coefficients for the signed derivative.
                if min(sign * d for d in (l, 3 * delta - l - r, r)) < 0:
                    raise ArithmeticError("nonmonotone interval")
                row.extend(
                    float(k)
                    for k in (left[j], l, 3 * delta - 2 * l - r, l + r - 2 * delta)
                )
            pieces.append(row)
        x0 = mp.findroot(lambda x: contract(x)[2] - contract(x)[1], (0.24, 0.30))
        return dict(boundary=float(b), onset=float(x0), per_unit=200, pieces=pieces)


if __name__ == "__main__":
    print(json.dumps(make(), separators=(",", ":")))
