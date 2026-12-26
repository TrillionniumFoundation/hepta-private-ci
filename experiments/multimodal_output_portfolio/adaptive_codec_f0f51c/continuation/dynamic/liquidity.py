"""Sufficient dominance over all reservations in [17,65], even with free future observations."""

import json
from fractions import Fraction
from pathlib import Path

import empirical
import reservation as pr
from optimum import decode
from reserve_policy import LOCK, verify_lock

HERE = Path(__file__).resolve().parent


def rational(x):
    return Fraction(float(x))


def record(x):
    return {"exact": str(x), "value": float(x)}


def audit(data, policy, seed, b, form="HE"):
    weights = list(map(rational, data["mass"][b]))
    w = [v / sum(weights) for v in weights]
    block = data["books"][str(seed) + form]
    raw = {
        k: [[(1 - rational(v)) / 4 for v in values] for values in block[i, b]]
        for i, k in enumerate(pr.MODES)
    }
    tag = {"HE": "joint", "HS": "supervised", "FE": "fixed"}[form]
    winners = []
    for denominator in pr.PRICES:
        item = policy[f"{seed}-{denominator}-{b}-{tag}"]
        plan = decode(tag, item["policy"])
        assert len(plan) == 2 and all(t[1] == (0,) for t, _ in plan)
        winners.append(next(t[0] for t, _ in plan if t[0] != "E"))
    assert len(set(winners)) == 1
    cheap = winners[0]
    q0 = [row[0] for row in raw[cheap]]
    q1 = [row[0] for row in raw["E"]]

    def dot(d, g):
        return sum(a * c for a, c in zip(d, g, strict=True))

    def diff(x, y):
        return [a - c for a, c in zip(x, y, strict=True)]

    summaries = []
    for endpoint in (q0, q1):
        tangent = [mass * (1 - 2 * t) for mass, t in zip(w, endpoint, strict=True)]
        price = dot(tangent, diff(q1, q0)) / 48
        base = dot(tangent, q0)
        rivals = []
        relaxed = []
        for mode, q in raw.items():
            if mode != "E":
                d = base - dot(tangent, [r[0] for r in q])
                if d or q0 != [r[0] for r in q]:
                    rivals.append((d, mode))
            for cap in sorted({pr.reserve(mode, p) for p in pr.PATHS if p}):
                ids = [
                    j for j, a in enumerate(pr.MENU) if pr.reserve(mode, a.path) <= cap
                ]
                if not ids or len(ids) == 1:
                    raise ArithmeticError("empty bound")
                # Permit one distinct delivery per hidden cell, including the fallback.
                best = [max(q[z][j] for j in ids) for z in pr.STATES]
                delta = dot(tangent, diff(best, q0))
                gap = price * (cap - 17) - delta
                required = max(Fraction(0), delta / price)
                relaxed.append((gap, mode, cap, required))
        if price <= 0 or min(rivals)[0] <= 0 or min(relaxed)[0] <= 0:
            raise ArithmeticError((form, seed, b, price, min(rivals), min(relaxed)))
        safety = min(relaxed)
        saved = min(Fraction(cap - 17) - none for _, _, cap, none in relaxed)
        summaries.append(
            {
                "price": record(price),
                "rival_slack": record(min(rivals)[0]),
                "continuation_slack": record(safety[0]),
                "closest": [safety[1], safety[2]],
                "byte_slack": record(saved),
                "checked": len(relaxed),
            }
        )
    delta = diff(q1, q0)
    polynomial = [
        sum(mass * t * (1 - t) for mass, t in zip(w, q0, strict=True)),
        sum(mass * (1 - 2 * t) * a for mass, a, t in zip(w, delta, q0, strict=True)),
        -sum(mass * d * d for mass, d in zip(w, delta, strict=True)),
    ]
    assert (
        polynomial[1] > 0
        and polynomial[2] < 0
        and polynomial[1] + 2 * polynomial[2] > 0
    )
    return {
        "small": cheap,
        "endpoints": summaries,
        "quadratic": [str(v) for v in polynomial],
    }


def check():
    data = empirical.tables()
    locked = verify_lock()["records"]
    results = {
        f"{seed}-{b}": audit(data, locked, seed, b)
        for seed in empirical.SEEDS
        for b in range(4)
    }
    fields = ("continuation_slack", "price", "rival_slack", "byte_slack")
    interval = {}
    entries = [c for r in results.values() for c in r["endpoints"]]
    for field in fields:
        values = [Fraction(c[field]["exact"]) for c in entries]
        interval[field] = [float(min(values)), float(max(values))]
    return {
        "program": empirical.digest(Path(__file__)),
        "input": empirical.digest(empirical.MASS),
        "policy": empirical.digest(LOCK),
        "endpoints": interval,
        "checks": sum(c["checked"] for c in entries),
        "cases": results,
    }


if __name__ == "__main__":
    result = check()
    print(result["endpoints"], result["checks"])
    with (HERE / "liquidity_v1.json").open("x") as f:
        print(json.dumps(result, sort_keys=True, indent=2), file=f)
