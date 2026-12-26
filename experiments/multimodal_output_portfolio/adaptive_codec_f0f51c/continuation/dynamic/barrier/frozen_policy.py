"""Evaluate degree-8 failure and degree-32 price responses under a fixed deployed policy."""

import argparse
import json
import math
from fractions import Fraction as R
from pathlib import Path

import empirical as emp
import freeze
import numpy as np
import optimum as opt
import reservation as pr
import scoring
import sympy as sp
from train_coverage import frozen_context

HERE = Path(__file__).resolve().parent
REF = Path(freeze.__file__).with_name("live_value_v1.json")
H = R(1, 8)
ONE = [R(1)]


def add(a, b):
    result = [R(0)] * max(len(a), len(b))
    for i, v in enumerate(a):
        result[i] += v
    for i, v in enumerate(b):
        result[i] += v
    while len(result) > 1 and not result[-1]:
        result.pop()
    return result


def scale(a, w):
    return [v * w for v in a]


def mul(a, b):
    result = [R(0)] * (len(a) + len(b) - 1)
    for i, v in enumerate(a):
        for j, u in enumerate(b):
            result[i + j] += v * u
    return add(result, [])


def transform(a):
    return add(a, scale(mul(a, a), -1))


def eval_poly(a, x):
    y = R(0)
    for c in reversed(a):
        y = y * x + c
    return y


def law_cells(law):
    actors, i, n = np.unique(law.actor, return_inverse=True, return_counts=True)
    result = {}
    for b in range(4):
        for z in range(4):
            rows = np.flatnonzero((law.b == b) & (law.z == z))
            if not len(rows):
                continue
            p = [R(1, len(actors) * int(n[i[r]])) for r in rows]
            mass = sum(p)
            result[b, z] = (rows, mass, np.array([float(x / mass) for x in p]))
    if sum(t[1] for t in result.values()) != 1:
        raise ArithmeticError("population")
    return result


def terms(bank, policies, cells, seed, early):
    conditional = {}
    for (b, z), (rows, mass, w) in cells.items():
        tag = f"{seed}-1024-{b}-joint"
        key = "65" if early else "99"
        items = policies[tag]["deployed"][key]["policy"]
        group = []
        for record, count in items:
            plan = pr.parse(record)
            pr.valid("joint", plan)
            grades = bank[str(seed) + plan[0] + "HE"][rows]
            for stop in pr.trace(plan, z, 1):
                a = pr.MENU[stop.j]
                q = grades[:, a.source, np.arange(4)]
                reward = q.sum(1) / 8 + q.min(1) / 2
                m = R(float(w @ np.exp(-4 * reward)))
                flow = [R(count, opt.TICK)]
                for _ in a.path:
                    flow = mul(flow, [R(1), R(-1)])
                if stop.failed:
                    flow = mul(flow, [R(0), R(1)])
                if eval_poly(flow, H) != R(stop.prob * count, pr.DEN * opt.TICK):
                    raise ArithmeticError("branch")
                group.append((flow, m, a.cost + 2 * stop.failed, stop.bits))
        total = []
        for f, _, _, _ in group:
            total = add(total, f)
        if total != ONE:
            raise ArithmeticError("failure probability")
        conditional[b, z] = (mass, group)
    return conditional


def coefficients(conditional, rate=None):
    result = []
    for b in range(4):
        root = []
        p = sum(m for (r, _), (m, _) in conditional.items() if r == b)
        if not p:
            continue
        for z in range(4):
            if (b, z) not in conditional:
                continue
            mass, paths = conditional[b, z]
            means = []
            bill = []
            for flow, m, k, bits in paths:
                if rate is None:
                    h = [eval_poly(flow, H)]
                    term = add([R(1, 4)], [R(0)] * k + [-m / 4])
                else:
                    h = flow
                    term = [(1 - m * R(math.exp(4 * k / rate))) / 4]
                means = add(means, mul(h, term))
                bill = add(bill, scale(h, -R(bits, pr.BIT)))
            root = add(root, scale(add(transform(means), bill), mass / p))
        result = add(result, scale(transform(root), p))
    if len(result) > (33 if rate is None else 9):
        raise ArithmeticError("degree")
    return result


def censor(poly):
    m = 1 << 40

    def value(i):
        return eval_poly(poly, R(i, m))

    lo, hi = m, 17 * m // 16
    if value(lo) <= 0:
        return {"status": "never", "at_zero": float(value(lo))}
    if value(hi) > 0:
        return {"status": "above"}
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if value(mid) > 0:
            lo = mid
        else:
            hi = mid
    if not value(lo) > 0 >= value(hi):
        raise ArithmeticError("price threshold")
    return {
        "status": "switch",
        "grid": m,
        "x": [lo, hi],
        "relative": [32 * math.log(v / m) for v in (lo, hi)],
        "sign_values": [float(value(v)) for v in (lo, hi)],
    }


def roots(poly):
    if len(poly) <= 1:
        return []
    x = sp.Symbol("p")
    f = sp.Poly.from_list(
        [sp.Rational(c.numerator, c.denominator) for c in reversed(poly)],
        x,
        domain=sp.QQ,
    )
    brackets = f.intervals(inf=0, sup=1, eps=sp.Rational(1, 1 << 42))
    return [
        {"lo": str(a), "hi": str(b), "times": int(n), "point": float((a + b) / 2)}
        for (a, b), n in brackets
    ]


def describe(poly):
    derivative = [v * i for i, v in enumerate(poly)][1:]
    return {
        "degree": len(poly) - 1,
        "zero": roots(poly),
        "turn": roots(derivative),
        "grid": [
            float(eval_poly(poly, p))
            for p in (R(0), H, R(1, 4), R(1, 2), R(3, 4), R(1))
        ],
        "coefficients": [str(v) for v in poly],
    }


def summarize(curves):
    return {
        "hazards": {str(d): describe(curves[d]) for d in pr.PRICES},
        "price": censor(curves[None]),
        "price_degree": len(curves[None]) - 1,
    }


def analyze(law, bank, policies, previous):
    cells = law_cells(law)
    seeds = {}
    total = {k: [] for k in (None, *pr.PRICES)}
    for seed in emp.SEEDS:
        actual = terms(bank, policies, cells, seed, False)
        early = terms(bank, policies, cells, seed, True)
        curves = {}
        for d, subtotal in total.items():
            polynomial = add(coefficients(actual, d), scale(coefficients(early, d), -1))
            curves[d] = polynomial
            total[d] = add(subtotal, scale(polynomial, R(1, 3)))
        old = previous["panels"]["1024"]["individual"]
        for d, column in ((128, "J_original"), (1024, "J")):
            delta = old[f"{seed}joint99"][column] - old[f"{seed}joint65"][column]
            if (
                abs(delta - float(eval_poly(curves[d], H))) > 1e-13
                or abs(delta - float(eval_poly(curves[None], R(math.exp(4 / d)))))
                > 1e-13
            ):
                raise ArithmeticError("direct scoring and polynomial disagree")
        seeds[str(seed)] = summarize(curves)
    return {"individual": seeds, "overall": summarize(total)}


def run(repo, root, rav, folder):
    previous = json.loads(REF.read_text())
    policies = freeze.verified()["records"]
    index, parent, *_ = frozen_context(repo, root)
    samples = {}
    for stage in ("ieo", "rav"):
        base = previous["results"][stage]
        law, bank, stamp = scoring.inputs(
            index, root, rav, stage, folder, parent["cut"]
        )
        if stamp != base["materials"]:
            raise ValueError("recording panel")
        samples[stage] = analyze(law, bank, policies, base)
        print(stage, samples[stage]["overall"]["price"], flush=True)
    return {
        "result": samples,
        "reference": emp.digest(REF),
        "program": emp.digest(Path(__file__)),
        "plan": emp.digest(HERE / "PLAN_ZH.md"),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("repo", "root", "rav", "folder"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    data = run(args.repo, args.root, args.rav, args.folder)
    with (HERE / "frozen_v1.json").open("x") as f:
        print(json.dumps(data, allow_nan=False, sort_keys=True, indent=2), file=f)
