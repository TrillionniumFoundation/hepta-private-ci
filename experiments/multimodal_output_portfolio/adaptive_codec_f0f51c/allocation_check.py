"""Exact checks and small independently interpretable allocation examples."""

import json
from dataclasses import replace
from fractions import Fraction as F
from pathlib import Path
from random import Random

from allocation import allocate, check, dot, hamiltonian


def identity(n, scale):
    return [[scale if i == j else 0 for j in range(n)] for i in range(n)]


def cost_change():
    # Four content coordinates and one reserve. Two-dimensional evidence
    # and budget state. Two independent exogenous shocks. All numbers are
    # manufactured to test the optimizer, not calibrated model estimates.
    price = [1, 2, 3, 4, 0]
    drift = [[1, -1], [1, -2], [2, -3], [2, -4], [0, 0]]
    base = [[F(1, 2), 0], [0, 0]]
    noise = [[[a, b], [0, 0]] for a, b in [(1, 0), (-1, 1), (0, 1), (1, -1), (0, 0)]]
    hessian = [[-1, 0], [0, 0]]
    p = [1, F(1, 8)]
    linear = [2, 2, 2, 3, 1]
    rows = []
    for eta in (0, 2):
        d, Q = hamiltonian(p, hessian, drift, noise, base, linear, identity(5, 5), eta)
        for cap in (0, 1, 2, 4):
            ans = allocate(d, Q, price, cap)
            x = ans.weights
            # Direct local objective, subtracting the control-free constant.
            S = [base[0][k] + dot(x, [v[0][k] for v in noise]) for k in range(2)]
            expected = (
                dot(x, linear) + dot(x, [dot(p, a) for a in drift]) - 5 * dot(x, x) / 2
            )
            expected -= (1 + eta) * (dot(S, S) - dot(base[0], base[0])) / 2
            if expected != ans.objective:
                raise ValueError("local objective expansion")
            rows.append(
                {
                    "eta": eta,
                    "cap": cap,
                    "allocation": [str(v) for v in x],
                    "cost": str(ans.expenditure),
                    "budget_price": str(ans.budget_price),
                    "relative_objective": str(ans.objective),
                }
            )
    return rows


def grid(n, k):
    if n == 1:
        yield (k,)
        return
    for r in range(k + 1):
        for suffix in grid(n - 1, k - r):
            yield (r, *suffix)


def exercise(count=96):
    rng = Random(260712)
    vertex_trials = corner = priced = rejected = 0
    for index in range(count):
        n = 2 + index % 5
        d = [rng.randrange(-5, 12) for _ in range(n)]
        c = [rng.randrange(5) for _ in range(n)]
        b = [min(c), max(c), F(min(c) + max(c), 2), min(c) + F(rng.randrange(9), 4)][
            index % 4
        ]
        a = [[rng.randrange(-2, 3) for _ in range(n)] for _ in range(n)]
        Q = [
            [
                sum(x * y for x, y in zip(row, col, strict=True)) + int(i == j)
                for j, col in enumerate(a)
            ]
            for i, row in enumerate(a)
        ]
        cert = allocate(d, Q, c, b)
        check(d, Q, c, b, cert)
        corner += sum(x > 0 for x in cert.weights) == 1
        priced += cert.budget_price > 0
        for key, value in [
            ("objective", cert.objective + F(1, 4096)),
            ("mass_price", cert.mass_price - 1),
            ("weights", tuple(x + F(1, 4096) for x in cert.weights)),
        ]:
            try:
                check(d, Q, c, b, replace(cert, **{key: value}))
            except ValueError:
                rejected += 1
            else:
                raise AssertionError("tampering missed")
        # Independent brute check on integer eighths. Direct doubled objective
        # scaled by 64, no solver routine in this loop.
        for v in grid(n, 8):
            if sum(x * y for x, y in zip(v, c, strict=True)) > 8 * b:
                continue
            lhs = 16 * sum(x * y for x, y in zip(v, d, strict=True)) - sum(
                v[i] * v[j] * Q[i][j] for i in range(n) for j in range(n)
            )
            if lhs > 128 * cert.objective:
                raise AssertionError("feasible grid point improved certified solution")
            vertex_trials += 1
    for args in [
        ([1, 2], [[1, 2], [2, 1]], [0, 1], 1),
        ([1, 2], [[1, 0], [1, 1]], [0, 1], 1),
        ([1, 2], identity(2, 1), [2, 3], 1),
        ([1.0, 2], identity(2, 1), [0, 1], 1),
    ]:
        try:
            allocate(*args)
        except ValueError:
            continue
        raise AssertionError("invalid instance accepted")
    return {
        "synthetic": True,
        "problems": count,
        "feasible_grid_points": vertex_trials,
        "one_hot": corner,
        "positive_shadow_price": priced,
        "modified_certificates_rejected": rejected,
        "coordinates": ["text", "image", "audio", "video", "reserve"],
        "examples": cost_change(),
    }


if __name__ == "__main__":
    result = exercise()
    with Path("allocation_v1.json").open("x") as out:
        print(json.dumps(result, indent=2), file=out)
    print({k: v for k, v in result.items() if k != "examples"})
