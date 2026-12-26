"""Freeze installed 32-bit causal portfolios and verify the linear support independently."""

import json
from collections import Counter
from fractions import Fraction
from pathlib import Path

import policy_tree

import empirical as data
import enumerate_policy as cross
import optimum as opt
import reservation as pr

HERE = Path(__file__).resolve().parent
LOCK = HERE / "strategies_v1.json"


def versions():
    files = [Path(m.__file__) for m in (opt, pr, cross, policy_tree, data)]
    return {
        p.name: data.digest(p)
        for p in (data.MASS, HERE / "PLAN_ZH.md", Path(__file__), *files)
    }


def generate(d):
    for seed in data.SEEDS:
        for denom in pr.PRICES:
            for b in range(4):
                cache = {}
                for arm in pr.ARMS:
                    key = str(seed) + pr.family(arm)
                    if key not in cache:
                        cache[key] = pr.Market(
                            {
                                mode: d["books"][key][i, b]
                                for i, mode in enumerate(pr.MODES)
                            },
                            d["mass"][b],
                            d["factors"][str(denom)],
                        )
                    yield f"{seed}-{denom}-{b}-{arm}", arm, cache[key]


def audit(market, arm, result):
    policy = opt.decode(arm, result["policy"])
    q, _, scale, low = opt.center(market, arm, policy, int(arm != "naive"))
    support, cost = cross.independent(market, arm, q, scale)
    const = Fraction(
        sum(w * x * x for w, x in zip(market.weights, q, strict=True)),
        market.mass * scale**2,
    )
    high = const + support / (market.mass * scale * market.den * 64)
    if not 0 <= high - low <= Fraction(1, 10**9) or (
        float(low),
        float(high),
        float(high - low),
    ) != (result["lower"], result["upper"], result["gap"]):
        raise ArithmeticError("independent global bound")
    if (
        result["risk_executed"] != float(opt.center(market, arm, policy, 1)[3])
        or result["reservation"] != opt.check(arm, policy) / opt.TICK
    ):
        raise ArithmeticError("budget or interruption")
    return float(cost / (market.mass * scale * market.den * 64))


def compute():
    output = {}
    for tag, arm, market in generate(data.tables()):
        result = opt.fit(market, arm)
        result["byte_price"] = audit(market, arm, result)
        output[tag] = result
    return {"versions": versions(), "records": output}


def verify_lock(deep=False):
    lock = json.loads(LOCK.read_text())
    if lock["versions"] != versions() or len(lock["records"]) != 288:
        raise ValueError("changed planning contract")
    if deep:
        for tag, arm, m in generate(data.tables()):
            r = lock["records"][tag]
            if audit(m, arm, r) != r["byte_price"]:
                raise ValueError("changed dual price")
    return lock


if __name__ == "__main__":
    doc = compute()
    with LOCK.open("x") as f:
        print(
            json.dumps(doc, separators=(",", ":"), allow_nan=False, sort_keys=True),
            file=f,
        )
    output = verify_lock(True)["records"]
    for k in ("gap", "steps", "peak", "reservation"):
        print(k, max(v[k] for v in output.values()))
    for arm in pr.ARMS:
        print(
            arm,
            Counter(
                (p[0], len(p[1]) > 1)
                for k, v in output.items()
                if k.endswith("-" + arm)
                for p, _ in v["policy"]
            ),
        )
