"""Train-only controller refinement, pinned to the original frozen content models."""

import argparse
import json
import os
from pathlib import Path

import numpy as np
import torch
from assessment import plan_for
from blend_rule import SEEDS
from freeze_nine import digest, verify
from outcome import utility
from recursive_value import branch, estimate, history
from screen import load
from select_rule import sha
from train_nine import key

import product as pr

HERE = Path(__file__).resolve().parent
FAMILIES = (("hepta", "E"), ("hepta", "S"), ("direct", "E"))
MODES = ("commit", "flex")


def models():
    for kind, arm in FAMILIES:
        for s in SEEDS:
            yield key(kind, s, arm)


def code():
    return {
        k: sha(HERE / k)
        for k in (
            "product.py",
            "freeze_public.py",
            "score_public.py",
            "test_product.py",
            "test_public.py",
            "PLAN_ZH.md",
            "../mixture/exact.py",
        )
    }


def write(path, data):
    msg = (
        json.dumps(data, allow_nan=False, sort_keys=True, separators=(",", ":")) + "\n"
    )
    with path.open("x") as f:
        f.write(msg)


def fit(law, u, classes, plans):
    table = estimate(law, u)
    records = {}
    for name, ids in classes.items():
        tabs = pr.split(law, u, ids)
        for mode in MODES:
            baseline = plan_for(plans, mode)
            value, h, _ = branch(table, baseline)
            if abs(value - plans[mode]["J"]) > 1e-14:
                raise ArithmeticError("wrong baseline")
            rows = [
                pr.decide(tab, tree, mode)
                for tab, tree in zip(tabs, baseline, strict=True)
            ]
            np.testing.assert_allclose(
                [r["baseline"] for r in rows], h, rtol=0, atol=2e-14
            )

            def score(field, block=rows):
                z = np.array([r[field] for r in block])
                return float(table.p @ (z - z * z))

            if abs(score("baseline") - value) > 2e-14:
                raise ArithmeticError("changed risk partition")
            records[name + "-" + mode] = {
                "roots": rows,
                "J": {
                    v: score(v) for v in ("baseline", "independent", "deploy", "upper")
                },
            }
    return records


def panel(dest, split, name, commitment):
    a = np.load(dest / (split + "-grades") / (name + ".npy"), allow_pickle=False)
    if digest(a) != commitment:
        raise ValueError("unknown media quality table")
    return a


def freeze(repo, study, dest, primary):
    version = code()
    lock = json.loads(primary.read_bytes())
    index, _stats, cut, _ = verify(study, repo, dest, lock)
    data, meta = load(study, "train", index)
    law = history(data, cut)
    bound = pr.threshold(data)
    classes = pr.observed(data, bound)
    out = {}
    for name in models():
        rule = lock["rules"][name]
        u = utility(panel(dest, "training", name, rule["grades"]))
        out[name] = fit(law, u, classes, rule["plans"])
        print(name, [r["J"]["deploy"] for r in out[name].values()], flush=True)
    if version != code():
        raise ValueError("modified study")
    return {
        "source": meta["panel_sha256"],
        "primary": sha(primary),
        "energy_threshold": float(bound),
        "code": version,
        "fit": out,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "primary", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    torch.set_num_threads(1)
    os.umask(0o077)
    write(a.out, freeze(a.repo, a.study, a.dest, a.primary))
