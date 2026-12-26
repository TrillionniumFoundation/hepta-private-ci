"""Reprice the original IEO actions once per grid point and keep the training policy."""

import argparse
import json
import os
from pathlib import Path

import assessment as ae
import numpy as np
import recursive_value as rv
import training_ieo as tr
from blend_rule import sample_weights
from flow import MODES
from material_ieo import catalog, read
from outcome import actual, utility
from policy_tree import FEE, FROM, Tree
from score_support import opened, original, panel
from train_coverage import PARENT

from thresholds import CAP, D, Entry, moment, standard_price

RATIOS = (0.0, 1 / 16, 1 / 8, 1 / 4, 1 / 2, 3 / 4, 1.0)
ALL = ("S", "E", *MODES)
NOW = (Tree(0),) * 4


def utilities(q, rate):
    selected = q[:, FROM, np.arange(4)]
    reward = selected.sum(2) / 8 + selected.min(2) / 2 - rate * FEE
    return -np.expm1(-4 * reward) / 4


def assess(law, q, u, plan, now, original):
    stats, j, bits = rv.trace(law, u, plan)
    nominal, action, reads = rv.trace(law, original, plan)
    if not (np.array_equal(j, action) and np.array_equal(bits, reads)):
        raise ArithmeticError("changed behavior")
    selected = actual(q, j)
    w = sample_weights(law.actor)
    return [
        stats["J"] - now,
        nominal["J"] - now,
        stats["mean_credits"],
        stats["mean_purchases"],
        stats["mean_bits"],
        *(w @ selected).tolist(),
        float(w @ selected.min(1)),
    ]


def train(law, q, record):
    measured = utility(q)
    if not np.array_equal(measured, utilities(q, 1.0)) or ae.fit(law, q) != record:
        raise ArithmeticError("changed policy")
    mass, m = moment(law, q)
    roots = [Entry(mass[b], m[b]).audit() for b in range(4)]
    decisions = []
    for rate in RATIOS:
        tab = rv.estimate(law, utilities(q, rate))
        if np.max(np.abs(tab.q - (1 - m * np.exp(4 * rate * FEE)) / 4)) > 1e-14:
            raise ArithmeticError("incorrect moment factorization")
        _, tree = rv.solve(tab)
        if rate == 1.0 and tree != ae.plan_for(record, "flex"):
            raise ArithmeticError("did not reproduce locked inference")
        for i, r in enumerate(roots):
            bound = r["pure"]
            a, b = bound["relative"]
            if (
                bool(tree[i].tails) and rate > b + 1e-9 and bound["status"] != "beyond"
            ) or (not tree[i].tails and rate < a - 1e-9):
                raise ArithmeticError("incorrect threshold")
            if rate == 1.0 and bool(tree[i].tails) != bound["nominal_enter"]:
                raise ArithmeticError("unexpected nominal action")
        decisions.append(tree)
    return roots, decisions


def inputs(root, stage, seed, mode):
    return (
        original(root, seed, mode, stage)
        if mode in "SE"
        else panel(root, str(seed) + mode, stage)
    )[0]


def train_only(repo, root, out):
    parent = json.loads(PARENT.read_text())
    lock = opened()
    train_raw, _ = read(root, catalog(repo), "train")
    law = rv.history(train_raw, parent["cut"])
    policies = {}
    for seed in tr.SEEDS:
        for mode in ALL:
            name = str(seed) + mode
            saved = (
                parent["rules"][f"{seed}AH{mode}"]
                if mode in "SE"
                else lock["models"][name]
            )
            q = inputs(root, "train", seed, mode)
            roots, plans = train(law, q, saved["plans"])
            policies[name] = {
                "model": saved["model"] if mode in "SE" else saved["state"],
                "roots": roots,
                "rules": [[t.record() for t in tree] for tree in plans],
            }
            print(name, [round(x["pure"]["relative"][0], 4) for x in roots], flush=True)
    with out.open("x") as fp:
        fp.write(
            tr.dumps(
                {
                    "models": policies,
                    "ratios": RATIOS,
                    "base": D,
                    "cap": CAP,
                    "nominal_grid": standard_price(),
                    "plan": tr.digest(Path(__file__).with_name("PLAN_ZH.md")),
                    "entry": tr.digest(Path(__file__).with_name("thresholds.py")),
                    "code": tr.digest(Path(__file__)),
                }
            )
        )


def evaluate(repo, root, lock, out):
    from policy_tree import recover

    parent = json.loads(PARENT.read_text())
    frozen = json.loads(lock.read_text())
    if (
        frozen["code"] != tr.digest(Path(__file__))
        or frozen["entry"] != tr.digest(Path(__file__).with_name("thresholds.py"))
        or tuple(frozen["ratios"]) != RATIOS
        or frozen["plan"] != tr.digest(Path(__file__).with_name("PLAN_ZH.md"))
    ):
        raise ValueError("different code")
    fit = opened()
    results = {
        "lock": tr.digest(lock),
        "ratios": RATIOS,
        "fields": [
            "gain",
            "subsidized",
            "credits",
            "buys",
            "bits",
            "text",
            "image",
            "sound",
            "video",
            "weakest",
        ],
    }
    bank = catalog(repo)
    for stage in ("train", "validation", "final"):
        data, _ = read(root, bank, stage)
        law = rv.history(data, parent["cut"])
        panels = {}
        for mode in ALL:
            blocks = []
            for seed in tr.SEEDS:
                name = str(seed) + mode
                row = frozen["models"][name]
                trained = (
                    parent["rules"][f"{seed}AH{mode}"]["model"]
                    if mode in "SE"
                    else fit["models"][name]["state"]
                )
                if row["model"] != trained:
                    raise ValueError("different model")
                q = inputs(root, stage, seed, mode)
                original_u = utility(q)
                fixed = rv.trace(law, original_u, NOW)[0]["J"]
                measurements = []
                for rate, rule in zip(RATIOS, row["rules"], strict=True):
                    plan = tuple(recover(a) for a in rule)
                    measurements.append(
                        assess(law, q, utilities(q, rate), plan, fixed, original_u)
                    )
                blocks.append(measurements)
            mean = np.mean(blocks, 0)
            if np.any(mean[:, 1] > mean[:, 0] + 1e-14):
                raise ArithmeticError("higher price cannot help for a fixed rule")
            panels[mode] = {
                "mean": mean.tolist(),
                "seeds": np.asarray(blocks)[:, :, :2].tolist(),
            }
        results[stage] = panels
        print(stage, flush=True)
    with out.open("x") as fp:
        fp.write(tr.dumps(results))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=("train", "score"))
    for k in ("repo", "root", "lock"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    if a.stage == "train":
        train_only(a.repo, a.root, a.lock)
    else:
        evaluate(a.repo, a.root, a.lock, a.lock.with_name("price_score_v1.json"))
