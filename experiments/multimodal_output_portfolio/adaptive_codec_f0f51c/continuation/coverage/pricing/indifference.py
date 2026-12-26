"""A single six-credit visual revision tree at both half and three-quarter price."""

import argparse
import json
from pathlib import Path

import assessment as ae
import numpy as np
import recursive_value as rv
from material_ieo import catalog, read
from policy_tree import MENU
from score_support import panel
from train_coverage import PARENT
from training_ieo import SEEDS, digest, dumps

HERE = Path(__file__).resolve().parent
LOCK = HERE / "price_lock_v1.json"


def check():
    data = json.loads(LOCK.read_text())
    if (
        data["ratios"][4:6] != [0.5, 0.75]
        or MENU[24].cost != 6
        or MENU[24].source != (0, 2, 0, 2)
    ):
        raise ValueError("price contract")
    wanted = [[0, False, []], [2, False, [[24, False, []]]]] * 2
    for seed in SEEDS:
        if data["models"][str(seed) + "C"]["rules"][4:6] != [wanted, wanted]:
            raise ValueError("decision change")


def coefficients(law, grades, w, use):
    # Low motion roots cancel. Every high motion root pays 6 units under the policy.
    index = law.b % 2 == 1
    a = np.asarray(MENU[24 if use else 0].source)
    q = grades[:, a, np.arange(4)]
    reward = q.sum(1) / 8 + 0.5 * q.min(1)
    moments = np.exp(-4 * reward)
    actor, inverse, n = np.unique(law.actor, return_inverse=True, return_counts=True)
    bins = (8 * inverse + 4 * (law.b // 2) + law.z)[index]

    def aggregate(x):
        cell = np.bincount(
            bins, weights=(x / n[inverse])[index], minlength=8 * len(actor)
        )
        return (w @ cell.reshape(len(actor), 8)).reshape(len(w), 2, 4)

    mass = aggregate(np.ones(len(q)))
    first = aggregate(moments)
    total = mass.sum(2)
    second = np.divide(
        first * first, mass, out=np.zeros_like(first), where=mass > 0
    ).sum(2)
    a = 3 * total / 16
    b = -first.sum(2) / 8
    c = -second / 16
    scale = np.divide(1.0, total, out=np.zeros_like(total), where=total > 0)
    return np.stack(
        [
            a - a * a * scale,
            b - 2 * a * b * scale,
            c - (2 * a * c + b * b) * scale,
            -2 * b * c * scale,
            -c * c * scale,
        ],
        axis=2,
    ).sum(1)


def gain(coeff, x):
    return np.polynomial.polynomial.polyval(x, coeff.T, tensor=False)


def analyse(law, block):
    n = len(np.unique(law.actor))
    w = ae.draws(n)
    change = []
    for q in block:
        v = coefficients(law, q, w, True)
        v[:, 0] -= coefficients(law, q, w, False).sum(1)
        change.append(v)
    c = np.mean(np.stack(change), axis=0)
    # Root is clipped to [0,1] with noncrossing draws counted explicitly.
    if not (c[:, 1:] <= 1e-14).all() or np.any(c[:, 1:].sum(1) >= 0):
        raise ArithmeticError("not decreasing")

    def f(t):
        return gain(c, np.exp(t * 6 / 32))

    lo = np.zeros(len(w))
    hi = np.ones(len(w))
    always = f(1.0) >= 0
    never = f(0.0) <= 0
    for _ in range(46):
        mid = (lo + hi) / 2
        take = f(mid) > 0
        lo = np.where(take, mid, lo)
        hi = np.where(take, hi, mid)
    x = np.where(always, 1.0, np.where(never, 0.0, (lo + hi) / 2))

    def summary(a):
        sample = a[1 + n :]
        return {
            "point": float(a[0]),
            "interval": np.quantile(sample, [0.025, 0.975]).tolist(),
            "positive": int(np.sum(sample > 0)),
            "leave_one": [float(min(a[1 : 1 + n])), float(max(a[1 : 1 + n]))],
        }

    return {
        "coefficients": c[0].tolist(),
        "relative_price": summary(x),
        "clipped": [int(never[n + 1 :].sum()), int(always[n + 1 :].sum())],
        "half": summary(f(0.5)),
        "three_quarters": summary(f(0.75)),
        "full": summary(f(1.0)),
    }


def run(repo, root):
    check()
    bank = catalog(repo)
    grid = json.loads((HERE / "price_score_v1.json").read_text())
    if grid["lock"] != digest(LOCK):
        raise ValueError("grid version")
    parent = json.loads(PARENT.read_text())
    out = {"lock": grid["lock"], "bootstrap": ae.DRAWS, "seed": ae.DRAW_SEED}
    for stage in ("train", "validation", "final"):
        raw, _ = read(root, bank, stage)
        law = rv.history(raw, parent["cut"])
        d = analyse(law, [panel(root, str(s) + "C", stage)[0] for s in SEEDS])
        expected = grid[stage]["C"]["mean"]
        for k, ref in (
            ("half", expected[4][0]),
            ("three_quarters", expected[5][0]),
            ("full", expected[4][1]),
        ):
            if abs(d[k]["point"] - ref) > 1e-13:
                raise ArithmeticError("polynomial and direct values")
        out[stage] = d
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("repo", type=Path)
    p.add_argument("root", type=Path)
    a = p.parse_args()
    output = run(a.repo, a.root)
    with (HERE / "break_even_v1.json").open("x") as fp:
        fp.write(dumps(output))
    print(output["final"])
