"""Publish every affine support interval and the deployable integer portfolios."""

import hashlib
import json
from fractions import Fraction as R
from pathlib import Path

import empirical
import optimum as op
import reservation as pr
import reserve_policy as rp

import curve
import pricing_check

HERE = Path(__file__).resolve().parent
LOCK = HERE / "frontier_v1.json"
SAMPLES = (65, 73, 82, 90, 99)


def versions():
    return {
        p.name: empirical.digest(p)
        for p in (
            Path(__file__),
            Path(curve.__file__),
            Path(pricing_check.__file__),
            HERE / "PLAN_ZH.md",
            rp.LOCK,
        )
    }


def evaluate(market, arm, policy, hazard, limit):
    q = [0] * 4
    charges = [0] * 4
    if (
        sum(n for _, n in policy) != op.TICK
        or sum(n * pr.valid(arm, a) for a, n in policy) > limit * op.TICK
        or any(type(n) is not int or n <= 0 for _, n in policy)
    ):
        raise ValueError("off-budget")
    for a, n in policy:
        credit, bits = market.features(a, hazard)
        for z in pr.STATES:
            q[z] += n * credit[z]
            charges[z] += n * bits[z]
    unit = op.TICK * market.den * pr.DEN
    return R(
        sum(
            market.weights[z] * (q[z] * (unit - q[z]) - market.fee * unit * charges[z])
            for z in pr.STATES
        ),
        market.mass * unit * unit,
    )


def deploy(solver, seg, c):
    x, _, h, _, _ = solver.state(seg, c)
    index = min(range(len(x)), key=lambda i: seg.active[i].cost)
    count = [int(op.TICK * v) for v in x]
    count[index] += op.TICK - sum(count)
    policy = tuple(
        (a.plan, num) for a, num in zip(seg.active, count, strict=True) if num
    )
    lower = evaluate(solver.market, solver.arm, policy, int(solver.arm != "naive"), c)
    risk = evaluate(solver.market, solver.arm, policy, 1, c)
    if not 0 <= h - lower < R(1, 10**9):
        raise ArithmeticError("lottery")
    return {
        "policy": policy,
        "H": float(h),
        "gap": float(h - lower),
        "paid": float(risk),
    }


def solve(market, arm):
    f = curve.Frontier(market, arm)
    pieces = f.solve()
    coverage = []
    for s in pieces:
        proof = []
        for c in (s.lo, s.hi):
            x, q, h, mu, nu = f.state(s, c)
            if pricing_check.price(market, arm, q, mu) != nu:
                raise ArithmeticError("missed reduced cost")
            proof.append(
                [
                    str(c),
                    float(h),
                    str(mu),
                    [str(t) for t in x],
                    hashlib.sha256(str((q, h, mu, nu)).encode()).hexdigest(),
                ]
            )
        coverage.append({"assets": [a.plan for a in s.active], "edges": proof})
    choices = {
        str(c): deploy(f, next(s for s in pieces if s.lo <= c <= s.hi), c)
        for c in SAMPLES
    }
    return {
        "intervals": coverage,
        "deployed": choices,
        "separations": f.separations,
        "pool": len(f.by_plan),
    }


def generate():
    rp.verify_lock()
    table = empirical.tables()
    result = {}
    for key, arm, m in rp.generate(table):
        if arm in ("joint", "naive"):
            result[key] = solve(m, arm)
    if len(result) != 72:
        raise ArithmeticError("roots")
    return {"sources": versions(), "records": result}


def verified():
    rp.verify_lock()
    lock = json.loads(LOCK.read_text())
    if lock["sources"] != versions():
        raise ValueError("frontier changed")
    return lock


if __name__ == "__main__":
    data = generate()
    with LOCK.open("x") as fp:
        print(
            json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False),
            file=fp,
        )
    rows = verified()["records"]
    print(
        len(rows),
        sum(len(r["intervals"]) for r in rows.values()),
        max(x["gap"] for r in rows.values() for x in r["deployed"].values()),
    )
