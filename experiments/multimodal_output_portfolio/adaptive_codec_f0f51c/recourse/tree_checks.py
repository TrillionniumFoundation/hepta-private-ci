"""Seeded nonempirical checks of optimization, price response, and re-solved derivatives."""

import argparse
import os
from pathlib import Path

import numpy as np
from select_rule import save, sha

import policy_tree as pt
import recursive_value as rv

HERE = Path(__file__).resolve().parent


def run():
    seed = 4516873
    rng = np.random.default_rng(seed)
    checked = 0
    for k in range(512):
        prob = rng.dirichlet(np.ones(4))
        u = rng.uniform(-0.07, 0.25, (4, len(pt.MENU)))
        if not k % 5:
            u = np.round(u, 2)
        scores = prob[:, None] * rv.transform(u, k % 2)
        v0 = pt.optimize(scores, prob, "commit")[0]
        v1 = pt.optimize(scores, prob, "one")[0]
        last = 2.0
        for cost in (0.0, pt.PRICE, 1 / 4096, 1 / 256, 1 / 32):
            v, t = pt.optimize(scores, prob, "flex", cost)
            a, b = pt.lookup(t)
            expected = float(prob @ b)
            if (
                expected > last + 1e-8
                or v < v0 - 1e-12
                or (cost == pt.PRICE and v < v1 - 1e-12)
            ):
                raise ArithmeticError("price response")
            last = expected
            true = float(scores[np.arange(4), a].sum() - cost * expected)
            if abs(v - true) > 6 / pt.SCALE + 1e-15:
                raise ArithmeticError("rounding")
            checked += 1
    worst = 0.0
    stable = 0
    for k in range(96):
        n = 96
        law = rv.Law(rng.integers(0, 20, n), np.arange(n) % 4, rng.integers(0, 4, n))
        u = rng.uniform(-0.05, 0.24, (n, len(pt.MENU)))
        tab = rv.estimate(law, u)
        chi = (k // 3) % 2
        mode = pt.READS[k % 3]
        _, policy = rv.solve(tab, mode, chi)
        _, w = rv.adjoint(law, tab, policy, chi)
        direction = rng.normal(size=u.shape)
        eps = 1e-7
        scores = []
        for sign in (-1, 1):
            a, t = rv.solve(rv.estimate(law, u + sign * eps * direction), mode, chi)
            if t != policy:
                break
            scores.append(a)
        if len(scores) == 2:
            error = abs((scores[1] - scores[0]) / (2 * eps) - np.sum(direction * w))
            worst = max(worst, float(error))
            stable += 1
    if stable < 90 or worst > 2e-9:
        raise ArithmeticError("directional check")
    return {
        "seed": seed,
        "inputs": 512,
        "price_comparisons": checked,
        "solves_per_table": 7,
        "directions": 96,
        "unchanged": stable,
        "max_abs": worst,
        "code": {
            k: sha(HERE / k)
            for k in (
                "tree_checks.py",
                "test_tree.py",
                "policy_tree.py",
                "recursive_value.py",
            )
        },
    }


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("out", type=Path)
    os.umask(0o077)
    report = run()
    print(report)
    save(a.parse_args().out, report)
