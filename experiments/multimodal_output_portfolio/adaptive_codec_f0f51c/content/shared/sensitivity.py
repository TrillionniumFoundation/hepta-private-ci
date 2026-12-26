"""Post hoc risk and speaker sensitivity, conditional on the same paired forecasts."""

import argparse
import itertools
import json
import math
from fractions import Fraction
from pathlib import Path

import numpy as np

from portfolio import ARMS, SEEDS, read


def compositions(n, k):
    if k == 1:
        yield (n,)
    else:
        for x in range(n + 1):
            for w in compositions(n - x, k - 1):
                yield (x, *w)


def ci(groups):
    n = len(groups)
    weights = np.array(list(compositions(n, n)), dtype=np.int64)
    mass = np.array(
        [
            math.factorial(n) // math.prod(math.factorial(int(k)) for k in row)
            for row in weights
        ]
    )
    if mass.sum() != n**n or not np.array_equal(mass @ weights, np.full(n, n**n)):
        raise ArithmeticError("enumeration")
    t = weights @ groups
    gains = np.log(t[:, 0] / t[:, 1]) / 4
    order = gains.argsort()
    ranks = mass[order].cumsum()
    return [
        float(gains[order[np.searchsorted(ranks, p * n**n)]]) for p in (0.025, 0.975)
    ]


def paired_test(moments, labels):
    grouped = []
    exact = []
    for g in np.unique(labels):
        z = moments[labels == g]
        grouped.append(z.mean(0))
        exact.append(
            sum(Fraction.from_float(float(v)) for v in z[:, 0])
            - sum(Fraction.from_float(float(v)) for v in z[:, 1])
        )
    t = np.array(grouped)
    threshold = sum(exact)
    extreme = sum(
        sum(a * b for a, b in zip(signs, exact, strict=True)) >= threshold
        for signs in itertools.product([-1, 1], repeat=len(t))
    )
    minus = t.sum(0) - t
    loo = np.log(minus[:, 0] / minus[:, 1]) / 4
    return {
        "paired_speaker_bootstrap_percentiles": ci(t),
        "one_sided_swap_counts": [extreme, 2 ** len(t)],
        "omit_one_speaker_range": [float(loo.min()), float(loo.max())],
    }


def compare(q, labels):
    initial = q[:, 0, :]
    revised = initial.copy()
    revised[:, [1, 3]] = q[:, 2, [1, 3]]
    price = 6 / 128.0
    profile = {}
    for beta in (0.0, 0.25, 0.5, 0.75, 1.0):

        def gross(z, w=beta):
            return (1 - w) * z.mean(1) + w * z.min(1)

        r = np.column_stack([gross(initial), gross(revised) - price])
        m = np.exp(-4 * r)
        delta = math.log(m[:, 0].mean() / m[:, 1].mean()) / 4
        row = {
            "mean_gain": float(np.diff(r.mean(0))[0]),
            "ce_gain": delta,
            "break_even_charge": price + delta,
        }
        if beta == 0.5:
            row.update(paired_test(m, labels))
        profile[str(beta)] = row
    return profile


def run(root):
    ref = json.loads(
        Path(__file__).resolve().parents[1].joinpath("score_v1.json").read_bytes()
    )
    earlier = json.loads(Path(__file__).with_name("portfolio_v1.json").read_bytes())
    out = {}
    for arm in ARMS:
        rows = [read(root, "diagnostic", arm + "-" + str(seed), ref) for seed in SEEDS]
        m = np.concatenate([z for t, y, z in rows])
        labels = np.concatenate([t.group for t, y, z in rows])
        r = compare(m, labels)
        old = earlier["diagnostic"][arm]["6"]["iv"]["vs_initial"]["gain"]
        if abs(r["0.5"]["ce_gain"] - old) > 1e-14:
            raise ValueError("wrong pair")
        out[arm] = r
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("result", type=Path)
    args = p.parse_args()
    report = run(args.folder)
    with args.result.open("x") as f:
        print(json.dumps(report, indent=2, allow_nan=False), file=f)
    for k, row in report.items():
        print(k, row["0.5"], [round(z["ce_gain"], 7) for z in row.values()])
