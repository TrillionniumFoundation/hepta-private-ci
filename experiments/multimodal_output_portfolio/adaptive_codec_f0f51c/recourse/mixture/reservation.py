"""Reservation prices for feedback under deterministic or unobserved randomized allocation."""

import argparse
import json
import os
from pathlib import Path

import numpy as np
import torch
from freeze_nine import digest, verify
from outcome import utility
from policy_tree import AT, PRICE, shapes
from recursive_value import estimate, history
from screen import load
from select_rule import sha

from exact import ZERO, Market, dot, optimize, rational


def frontier(points, prob):
    """One maximum gross payoff for each attainable expected bit count."""
    if len(points) != 4 or len(prob) != 4 or min(prob) < 0 or sum(prob) != 1:
        raise ValueError("signal mass")
    cache = {}
    lines = {}
    for partition in shapes("flex"):
        value = count = ZERO
        for path, rows, bits in partition:
            k = path, rows
            if k not in cache:
                cache[k] = max(sum(points[z][j] for z in rows) for j in AT[path])
            value += cache[k]
            count += bits * sum(prob[z] for z in rows)
        lines[count] = max(lines.get(count, value), value)
    return lines


def threshold(lines):
    if ZERO not in lines or min(lines) < ZERO:
        raise ValueError("missing commitment")
    return max([ZERO] + [(v - lines[ZERO]) / n for n, v in lines.items() if n])


def intercepts(market, center=None):
    return tuple(
        tuple(
            p * ((v - v * v) if center is None else (1 - 2 * center[i]) * v)
            for v in row
        )
        for i, (p, row) in enumerate(zip(market.p, market.q, strict=True))
    )


def active(lines, price):
    return max((v - n * price, -n) for n, v in lines.items())[0]


def audit(mass, q):
    current = rational(PRICE)
    det, private, _ = optimize(Market(mass, q, "commit"))
    base = Market(mass, q, "flex")
    lines = frontier(intercepts(base), base.p)
    tangent = frontier(intercepts(base, private.q), base.p)
    if lines[ZERO] != det.h or tangent[ZERO] != base.tangent(private.q, private):
        raise ArithmeticError("commitment disagreement")
    crit = threshold(lines)
    limit = threshold(tangent)
    oracle = dot(base.p, ((max(row) - max(row) ** 2) for row in base.q))
    free = active(lines, ZERO)
    if not oracle >= free >= det.h or limit < 0:
        raise ArithmeticError("ordering")
    checks = {}
    for label, p in (("paid", current), ("free", ZERO)):
        m = Market(mass, q, "flex", price=p)
        actual, mix, _ = optimize(m)
        if (
            actual.h != active(lines, p)
            or (actual.h > det.h) != (p < crit)
            or (mix.h > private.h) != (p < limit)
            or mix.h > oracle
            or active(tangent, p) != m.tangent(private.q, m.linear(private.q))
        ):
            raise ArithmeticError("incorrect optimum")
        checks[label] = (actual, mix)
    for cutoff, grid in ((crit, lines), (limit, tangent)):
        if active(grid, cutoff) != grid[ZERO] or (
            cutoff and active(grid, cutoff / 2) <= grid[ZERO]
        ):
            raise ArithmeticError("non-sharp price")
    if crit > 0 and limit == 0 and det.h == private.h:
        raise ArithmeticError("private feasible set")
    midpoint = None
    if crit != limit:
        fee = (crit + limit) / 2
        if fee <= rational(0.1):
            point, local, _ = optimize(Market(mass, q, "flex", price=fee))
            if (point.h > det.h) != (fee < crit) or (local.h > private.h) != (
                fee < limit
            ):
                raise ArithmeticError("intermediate price")
            midpoint = {
                "price": float(fee),
                "deterministic_gain": float(point.h - det.h),
                "private_gain": float(local.h - private.h),
                "bits": float(local.n),
                "weight": [float(w) for w in local.weight],
                "support": [c.tree.record() for c in local.support],
            }
    summary = {
        "between": midpoint,
        "commit": float(det.h),
        "private_commit_gain": float(private.h - det.h),
        "deterministic_price": float(crit),
        "private_price": float(limit),
        "price_lines": len(lines),
        "oracle_gap": float(oracle - det.h),
        "unavailable_information": float(oracle - free),
        "free_gain": float(free - det.h),
        "paid_gain": float(checks["paid"][0].h - det.h),
        "free_private_gain": float(checks["free"][1].h - private.h),
        "paid_private_gain": float(checks["paid"][1].h - private.h),
        "paid_bits": float(checks["paid"][0].n),
        "free_bits": float(checks["free"][0].n),
    }
    return summary, {
        "commit": det.h,
        "private": private.h,
        "oracle": oracle,
        "free": free,
        "paid": checks["paid"][0].h,
        "free_private": checks["free"][1].h,
        "paid_private": checks["paid"][1].h,
    }


def summarize(tab):
    prior = tuple(sum(map(rational, row)) for row in tab.mass)
    prior = tuple(v / sum(prior) for v in prior)
    rows = [audit(mass, q) for mass, q in zip(tab.mass, tab.q, strict=True)]
    values = {k: dot(prior, (t[k] - t[k] ** 2 for _, t in rows)) for k in rows[0][1]}
    gains = {k: float(v - values["commit"]) for k, v in values.items() if k != "commit"}
    return {
        "roots": [s for s, _ in rows],
        "commit": float(values["commit"]),
        "gain": gains,
    }


def run(repo, study, dest, primary):
    main = json.loads(primary.read_bytes())
    group, _, cut, _ = verify(study, repo, dest, main)
    raw, _ = load(study, "train", group)
    law = history(raw, cut)
    examined = {}
    for name, r in main["rules"].items():
        grades = np.load(dest / "training-grades" / (name + ".npy"), allow_pickle=False)
        if digest(grades) != r["grades"]:
            raise ValueError("wrong grades")
        report = summarize(estimate(law, utility(grades)))
        if (
            abs(report["commit"] - r["plans"]["commit"]["J"]) > 1.3e-12
            or abs(report["commit"] + report["gain"]["paid"] - r["plans"]["flex"]["J"])
            > 1.3e-12
        ):
            raise ArithmeticError("different optimum")
        examined[name] = report
        print(name, *(float(f"{v:.5g}") for v in report["gain"].values()), flush=True)
    return {
        "source": sha(primary),
        "code": sha(Path(__file__)),
        "price": PRICE,
        "training": examined,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "primary", "out"):
        p.add_argument(k, type=Path)
    args = vars(p.parse_args())
    path = args.pop("out")
    torch.set_num_threads(1)
    os.umask(0o077)
    report = run(**args)
    with path.open("x") as file:
        file.write(
            json.dumps(report, allow_nan=False, sort_keys=True, separators=(",", ":"))
            + "\n"
        )
