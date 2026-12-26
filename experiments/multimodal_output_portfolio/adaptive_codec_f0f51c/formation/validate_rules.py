"""Choose smoothing by validation, with all root and signal tables fitted on train."""

import argparse
import os
from pathlib import Path

import numpy as np
from select_rule import CORPORA, save, sha

from encoder import ALL, FINISH, PRICE, ROOTS, SCALE, WIDTHS, Code, all_kinds
from market import TAUS, arrays, counts, curves, judge, market, thresholds

HERE = Path(__file__).resolve().parent
METHODS = ("immediate", "fixed", "zero", "common", "sensor", "flex")


def files():
    return {
        n: sha(HERE / n)
        for n in (
            "PLAN_ZH.md",
            "encoder.py",
            "market.py",
            "validate_rules.py",
            "test_rules.py",
            "score_rules.py",
            "../blend/blend_rule.py",
            "../blend/curves.py",
        )
    }


def train(data, tau, price=PRICE, chi=1.0):
    p, s = counts(data)
    scores = curves(p, s, tau, chi)
    root = p.sum(1)
    sol = [all_kinds(row, price)[0] for row in scores]
    full = np.einsum("b,bza->a", root, scores)
    fixed = int(np.argmax(full))
    plans = {
        "immediate": (FINISH,) * ROOTS,
        "fixed": (Code(0, (ALL,), (fixed,)),) * ROOTS,
    }
    for key in (*WIDTHS, "sensor", "flex"):
        plan = tuple(item[key][1] for item in sol)
        plans[key] = plan
        if tau == 0:
            value = root @ np.asarray([item[key][0] / SCALE for item in sol])
            if abs(judge(data, plan, price, chi)["J"] - value) > 4 / SCALE + 5e-15:
                raise ArithmeticError("wrong fitted objective")
    return plans


def choose(folder, name):
    raw = arrays(folder, name, "train")
    cut = thresholds(raw)
    tr = market(raw, cut)
    val = market(arrays(folder, name, "validation"), cut)
    if set(tr.actor) & set(val.actor):
        raise ValueError("speaker contamination")
    registry = {m: [] for m in METHODS}
    for tau in TAUS:
        plans = train(tr, tau)
        for k, plan in plans.items():
            method = "common" if type(k) is int else k
            info = {
                "tau": tau,
                "width": k if method == "common" else None,
                "plan": [c.record() for c in plan],
                "validation": judge(val, plan),
            }
            registry[method].append(info)
            if k == 0:
                registry["zero"].append(info)
    choices = {}
    for k, options in registry.items():
        # The candidates already put larger smoothing and narrower common codes first.
        best = int(np.argmax([o["validation"]["J"] for o in options]))
        choices[k] = {"selected": best, "options": options}
    return {
        "cut": cut,
        "train_cells": counts(tr)[0].tolist(),
        "input": {
            f.name: sha(f)
            for s in ("train", "validation")
            for f in sorted(folder.glob(f"{name}-{s}-*.npz"))
        },
        "choices": choices,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("lock", type=Path)
    args = p.parse_args()
    os.umask(0o077)
    save(
        args.lock,
        {"code": files(), **{name: choose(args.folder, name) for name in CORPORA}},
    )
