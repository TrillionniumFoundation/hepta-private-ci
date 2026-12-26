"""Exact training entry signs on a dyadic grid, including fallback utility after a debit."""

import json
import math
from fractions import Fraction as R
from functools import lru_cache
from pathlib import Path

import empirical as emp
import reservation as pr

HERE = Path(__file__).resolve().parent
X = 1 << 38
P = 1 << 40
XT = 1 << 112
FAILS = (0, 1, 2, 4, 8, 12)


def bracket(denom):
    x = R(4, denom)
    lower = sum(x**i / math.factorial(i) for i in range(26))
    upper = lower + x**26 / math.factorial(26) / (1 - x / 27)
    a, b = math.floor(lower * XT), math.ceil(upper * XT)
    if b - a != 1:
        raise ArithmeticError("exp enclosure")
    return a, b


def grouped(g):
    p0 = tuple(z for z in pr.STATES if not z & g)
    p1 = tuple(z for z in pr.STATES if z & g)
    return (pr.STATES,), (p0, p1)


class Entry:
    def __init__(self, table, key, b):
        raw, self.den = pr.dyadic(table["books"][key][:, b])
        self.m = raw.tolist()
        self.w = pr.dyadic(table["mass"][b])[0].tolist()
        self.base = [row[0] for row in self.m[0]]
        self.coeff = [
            s * (self.den + a) for s, a in zip(self.w, self.base, strict=True)
        ]
        for mode in self.m[1:]:
            if (
                sum(
                    y * (row[0] - a)
                    for y, row, a in zip(self.coeff, mode, self.base, strict=True)
                )
                < 0
            ):
                raise ArithmeticError("immediate step differs")
        self.calls = 0

    def function(self, n, d):
        if n < d or d < 4:
            raise ValueError("price")
        scale = d**8
        powers = [n**j * d ** (8 - j) for j in range(9)]
        bills = [w * (8 * self.den**2 * scale // pr.BIT) for w in self.w]
        patterns = []
        for mode in self.m:

            @lru_cache(None)
            def stop(path, states, failed, mode=mode):
                return max(
                    sum(
                        self.coeff[z]
                        * (
                            self.base[z] * scale
                            - mode[z][j] * powers[pr.COSTS[j] + 2 * failed]
                        )
                        for z in states
                    )
                    for j in pr.permitted(path, failed)
                )

            for g in (1, 2):
                later = 3 - g
                initial_failure = stop((), pr.STATES, g)
                for partition in grouped(g):
                    branches = []
                    charge = sum(bills) if len(partition) > 1 else 0
                    for states in partition:
                        immediate = stop((g,), states, 0)
                        second_failure = stop((g,), states, later)
                        no_read = stop((g, later), states, 0)
                        yes_read = sum(
                            stop(
                                (g, later),
                                tuple(z for z in states if int(bool(z & later)) == i),
                                0,
                            )
                            for i in (0, 1)
                        ) - sum(bills[z] for z in states)
                        branches.append(
                            (immediate, second_failure, max(no_read, yes_read))
                        )
                    patterns.append((initial_failure, branches, charge))
            stop.cache_clear()

        def margin(h):
            if type(h) is not int or not 0 <= h <= P:
                raise ValueError("failure rate")
            self.calls += 1
            alive = P - h
            return max(
                h * P * f
                + alive
                * (sum(max(P * t, h * r + alive * v) for t, r, v in branches) - P * fee)
                for f, branches, fee in patterns
            )

        return margin


def interval(fn, lo, hi):
    def sign(x):
        return (x > 0) - (x < 0)

    if fn(lo) <= 0:
        return {
            "status": "never",
            "bounds": [lo, lo],
            "signs": [sign(fn(lo)), sign(fn(hi))],
        }
    if fn(hi) > 0:
        return {
            "status": "beyond",
            "bounds": [hi, hi],
            "signs": [sign(fn(lo)), sign(fn(hi))],
        }
    while hi - lo > 1:
        m = (lo + hi) // 2
        if fn(m) > 0:
            lo = m
        else:
            hi = m
    signs = [sign(fn(lo)), sign(fn(hi))]
    if signs[0] != 1 or signs[1] > 0:
        raise ArithmeticError("switch")
    return {"status": "switch", "bounds": [lo, hi], "signs": signs}


def analyze(data, seed, b):
    e = Entry(data, str(seed) + "HE", b)

    @lru_cache(320)
    def f(n):
        return e.function(n, X)

    prices = {}
    for i in FAILS:
        hazard = P * i // 16
        row = interval(lambda n, h=hazard: f(n)(h), X, 17 * X // 16)
        row["price"] = [32 * math.log(n / X) for n in row["bounds"]]
        prices[str(i)] = row
    risks = {}
    for rate in pr.PRICES:
        runs = [interval(e.function(n, XT), 0, P) for n in bracket(rate)]
        if runs[0] != runs[1]:
            raise ArithmeticError("unresolved hazard rounding")
        out = runs[0]
        out["hazard"] = [j / P for j in out["bounds"]]
        risks[str(rate)] = out
        for i, p in prices.items():
            if p["status"] == "switch":
                buy = p["price"][0] > 128 / rate
                actual = (
                    out["status"] == "switch"
                    and i.isdigit()
                    and int(i) / 16 <= out["hazard"][0]
                )
                if buy != actual:
                    raise ArithmeticError("price and hazard order")
    return {"first_price": prices, "first_risk": risks, "comparisons": e.calls}


def run():
    data = emp.tables()
    roots = {f"{s}-{b}": analyze(data, s, b) for s in emp.SEEDS for b in range(4)}
    return {
        "roots": roots,
        "grid": {"x": X, "h": P, "exp": XT, "hazard_divisor": 16},
        "sources": {
            p.name: emp.digest(p)
            for p in (Path(__file__), HERE / "PLAN_ZH.md", emp.MASS, Path(pr.__file__))
        },
    }


if __name__ == "__main__":
    result = run()
    with (HERE / "entry_v1.json").open("x") as f:
        print(json.dumps(result, indent=2, sort_keys=True), file=f)
    print(sum(x["comparisons"] for x in result["roots"].values()))
