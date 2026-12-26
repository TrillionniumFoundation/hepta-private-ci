"""An independent multiple-choice knapsack checks exact prices, parity and tie cases."""

import hashlib
import itertools
import json
import random
from fractions import Fraction
from pathlib import Path

import exact_budget as eb

HERE = Path(__file__).resolve().parent


def dp(n, g, limit):
    old = [0] * (limit + 1)
    for k, count in enumerate(n):
        for _ in range(count):
            old = [
                max(old[h - c] + g[k][m] for m, c in enumerate(eb.COST) if h >= c)
                for h in range(limit + 1)
            ]
    return old


def check():
    rng = random.Random(1732923)
    tested = 0
    exact = 0
    digest = hashlib.sha256()
    for trial in range(600):
        n = [rng.randint(0, 11) for _ in range(4)]
        if trial < 256:
            n = list(itertools.product(range(4), repeat=4))[trial]
        g = [[rng.randint(-8, 8) for _ in range(9)] for _ in range(4)]
        if trial % 5 == 1:
            for row in g:
                for i in range(9):
                    row[i] = 2 * eb.COST[i] + row[0]
        if trial % 7 == 3:
            g = [[Fraction(x, rng.randint(1, 73)) for x in row] for row in g]
        best = dp(n, g, 2 * sum(n) + 1)
        for cap, amount in enumerate(best):
            plan = eb.linear(n, cap, g)
            got = sum(
                int(t) * v
                for row, terms in zip(plan, g, strict=True)
                for t, v in zip(row, terms, strict=True)
            )
            if got != amount:
                raise ArithmeticError((n, g, cap, amount, got))
            digest.update(plan.astype("<i8").tobytes())
            tested += 1
            exact += int(trial % 7 == 3)
    return {
        "optimal": tested,
        "rational": exact,
        "policy_sequence": digest.hexdigest(),
        "sources": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (Path(__file__), Path(eb.__file__), HERE / "BATCH_ZH.md")
        },
    }


if __name__ == "__main__":
    r = check()
    print(r)
    p = HERE / "capacity_v1.json"
    if p.exists():
        if json.loads(p.read_text()) != r:
            raise ValueError("inconsistent rerun")
    else:
        with p.open("x") as out:
            print(json.dumps(r, indent=2, sort_keys=True), file=out)
