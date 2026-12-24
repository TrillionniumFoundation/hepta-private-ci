"""Finite-section energy bounds from exact rational frequency polynomials and paired SHD records."""

from fractions import Fraction as Q
from math import comb
import json
from pathlib import Path

import numpy as np

from roll_audio import ARMS, SEEDS, derivative_check
from roll_cell import table, RATE, N


def square(poly):
    # |P(exp(i*w))|^2 in x=cos(w) using the first four Chebyshev polynomials.
    p = list(poly) + [Q(0)] * (4 - len(poly))
    a, b, c, d = [sum(v * w for v, w in zip(p, p[k:])) for k in range(4)]
    return a - 2 * c, 2 * b - 6 * d, 4 * c, 8 * d


def positive(c, left=-1, right=1, depth=0):
    # Convert this cubic to Bernstein form. Bisect only when the hull is inconclusive.
    l, r = Q(left), Q(right)
    a = [
        (r - l) ** k * sum(c[j] * comb(j, k) * l ** (j - k) for j in range(k, 4)) for k in range(4)
    ]
    weights = [sum(a[j] * Q(comb(i, j), comb(3, j)) for j in range(i + 1)) for i in range(4)]
    if min(weights) > 0:
        return 1
    if depth >= 20:
        raise ArithmeticError("frequency lower bound failed")
    mid = (l + r) / 2
    return positive(c, l, mid, depth + 1) + positive(c, mid, r, depth + 1)


def bound(dtype):
    controls = table().astype(dtype)

    def center(column):
        i = N // 2 + 1
        a, b, c = map(Q, controls[i - 1 : i + 2, column].tolist())
        return (a + 6 * b + c) / 8, (c - a) * RATE / 2

    f, fx = center(0)
    h, hx = center(1)
    g = f - h * fx / hx
    k = -Q(65, 100) * hx / (1 + 2 * f)
    rho = Q(35, 100)
    drive = Q(85, 1000)
    beta = Q(15, 1000)
    num = [drive * k * v for v in (1, g, g)]
    den = [1, f - rho - beta * k, f * (1 - rho) - beta * k * g, -rho * f - beta * k * g]
    assert sum(map(abs, num[1:])) < num[0] and sum(map(abs, den[1:])) < 1
    low, high = Q(10141, 100000), Q(31672, 100000)
    a, b = square(num), square(den)
    splits = [
        positive([v - low**2 * w for v, w in zip(a, b)]),
        positive([high**2 * w - v for v, w in zip(a, b)]),
    ]
    return dict(
        low=float(low),
        high=float(high),
        condition=float(high / low),
        leaves=splits,
        numerator=list(map(float, num)),
        denominator=list(map(float, den)),
    )


def audit():
    records = {}
    for mode in ("fold", "official"):
        rows = []
        for j, seed in enumerate(SEEDS):
            r = json.loads(Path(f"roll_audio_{mode}_{j}.json").read_text())
            assert r["seed"] == seed and len(r["runs"]) == 29
            n = np.array(r["counts"])
            assert len(n) == 12 and sum(n) == r["test"]
            if mode == "official":
                assert (r["train"], r["test"]) == (8156, 2264) and list(n[4:6]) == [900, 940]
            else:
                assert r["train"] + r["test"] == 8156 and (n > 0).sum() == 2
            for rec in r["runs"].values():
                hit = np.array(rec["speaker"])
                assert np.all((hit >= 0) & (hit <= n)) and hit.sum() == rec["right"]
                assert len(bytes.fromhex(rec["pred"])) == 32 and rec["query"] > 0
                assert rec.get("fit", rec.get("head_only")) > 0
            rows.append(r)
        records[mode] = rows
    assert sum(r["test"] for r in records["fold"]) == 8156
    people = np.stack([r["counts"] for r in records["fold"]]) > 0
    assert np.array_equal(people.sum(0), [1, 1, 1, 1, 0, 0, 1, 1, 1, 1, 1, 1])
    expected = {m + "_" + a for m in ("both", "first", "bp") for a in ARMS}
    expected.update(("both_roll_ridge", "first_roll_ridge"))
    print("arm fold clip/subject, official clip/subject, new/known, fit-or-head/query seconds")
    for key in sorted(expected):
        values = []
        for mode, rows in records.items():
            yes = np.array([r["runs"][key]["speaker"] for r in rows])
            n = np.array([r["counts"] for r in rows])
            values.extend([100 * yes.sum() / n.sum(), 100 * (yes[n > 0] / n[n > 0]).mean()])
            if mode == "official":
                un = np.isin(np.arange(12), [4, 5])
                values.extend(100 * yes[:, m].sum() / n[:, m].sum() for m in (un, ~un))
                for tag in ("head_only" if key.endswith("_ridge") else "fit", "query"):
                    values.append(np.median([r["runs"][key][tag] for r in rows]))
        print(key, *np.round(values, 5))


if __name__ == "__main__":
    for dtype in (np.float64, np.float32):
        print(dtype, bound(dtype))
    for n in (8, 64, 128):
        d = derivative_check(n)
        assert (
            max(d[k] for k in ("forward", "inverse", "chunks")) < 1e-12 and d["condition"] < 3.124
        )
        print(d)
    audit()
