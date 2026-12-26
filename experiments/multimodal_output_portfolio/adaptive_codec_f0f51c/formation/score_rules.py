"""Evaluate frozen internal feedback choices on the two previously seen panels."""

import argparse
import json
import os
from pathlib import Path

import numpy as np
from select_rule import CORPORA, save, sha

from encoder import PRICE, PRICES
from market import arrays, by_person, judge, market, policies, rescore
from validate_rules import METHODS, files, train

COMPARED = ("zero", "common", "sensor")


def bootstrap(data, plans, baseline):
    n = len(np.unique(data.actor))
    rng = np.random.default_rng(47177)
    samples = rng.multinomial(n, [1 / n] * n, size=32768) / n
    leave = (1 - np.eye(n)) / (n - 1)
    weights = np.vstack((np.full((1, n), 1 / n), leave, samples))
    results = {}
    table = {}
    for name, plan in plans.items():
        joint = by_person(data, plan)
        est = np.concatenate(
            [rescore(joint, block) for block in np.array_split(weights, 16)]
        )
        if abs(est[0] - baseline[name]["J"]) > 1e-14:
            raise ArithmeticError("different empirical score")
        table[name] = est
    for name in COMPARED:
        d = table["flex"] - table[name]
        correction = (n - 1) * (d[0] - d[1 : n + 1].mean())
        results[name] = {
            "gain": float(d[0]),
            "paired_interval": np.quantile(d[n + 1 :], [0.025, 0.975]).tolist(),
            "leave_one_range": [float(d[1 : n + 1].min()), float(d[1 : n + 1].max())],
            "jackknife_estimate": float(d[0] + correction),
            "bootstrap_above": int((d[n + 1 :] > 0).sum()),
        }
    return results


def run(folder, corpus, lock):
    if any(sha(folder / k) != v for k, v in lock["input"].items()):
        raise ValueError("different training or validation")
    tr, val, test = [
        market(arrays(folder, corpus, s), lock["cut"])
        for s in ("train", "validation", "final")
    ]
    if (set(tr.actor) | set(val.actor)) & set(test.actor):
        raise ValueError("overlap")
    plans = {}
    chosen = {}
    scores = {}
    for name in METHODS:
        record = lock["choices"][name]
        index = record["selected"]
        if int(np.argmax([z["validation"]["J"] for z in record["options"]])) != index:
            raise ValueError("changed validation selection")
        opt = record["options"][index]
        plan = policies(opt["plan"])
        if judge(val, plan) != opt["validation"]:
            raise ValueError("different validation")
        key = opt["width"] if name == "common" else 0 if name == "zero" else name
        if plan != train(tr, opt["tau"])[key]:
            raise ValueError("plan mismatch")
        plans[name] = plan
        scores[name] = judge(test, plan)
        chosen[name] = {
            "tau": opt["tau"],
            "common": opt["width"],
            "widths": [r.width for r in plan],
            "purchases": [r.purchase for r in plan],
            "train_J": judge(tr, plan)["J"],
            "validation_J": opt["validation"]["J"],
        }
    tau = chosen["flex"]["tau"]
    sensitivity = []
    prev = np.full(4, 3)
    for price, chi in [*((p, 1.0) for p in PRICES), (0.0, 0.0)]:
        flex = train(tr, tau, price, chi)["flex"]
        widths = np.asarray([r.width for r in flex])
        if chi == 1:
            if (widths > prev).any():
                raise ArithmeticError("pricing")
            prev = widths
        row = judge(test, flex, price, chi)
        if price == PRICE and row != scores["flex"]:
            raise ValueError("different primary result")
        if chi == 0 and abs(row["J"] - (1 - np.exp(-4 * row["ce"])) / 4) > 1e-14:
            raise ArithmeticError("risk-only mismatch")
        sensitivity.append(
            {
                "price": price,
                "chi": chi,
                "widths": widths.tolist(),
                "scores": row,
                "plan": [r.record() for r in flex],
            }
        )
    return {
        "speakers": len(np.unique(test.actor)),
        "rows": len(test.actor),
        "panels": {
            f.name: sha(f) for f in sorted(folder.glob(f"{corpus}-final-*.npz"))
        },
        "scores": scores,
        "selected": chosen,
        "flex_minus": bootstrap(test, plans, scores),
        "sensitivity": sensitivity,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("folder", "seal", "output"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    seal = json.loads(a.seal.read_text())
    if files() != seal["code"]:
        raise ValueError("code changed")
    save(
        a.output,
        {"seal": sha(a.seal), **{c: run(a.folder, c, seal[c]) for c in CORPORA}},
    )
