"""Evaluate private mixtures only on training-side empirical distributions."""

import argparse
import os
from pathlib import Path

import numpy as np
import torch
from freeze_nine import digest, normal
from outcome import evaluate, utility
from policy_tree import READS
from recursive_value import ERROR, estimate, history, solve
from screen import groups, load
from select_rule import save, sha
from train_nine import key, restore

from exact import global_value

HERE = Path(__file__).resolve().parent


def report(table, mode):
    base, best, roots = global_value(table, mode)
    v, _ = solve(table, mode)
    if abs(v - float(base)) > ERROR or best < base:
        raise ArithmeticError("unexplained difference")
    return {
        "deterministic": float(base),
        "private": float(best),
        "improvement": float(best - base),
        "rounded_error": abs(v - float(base)),
        "support": [
            {
                "weights": [str(w) for w in b.weight],
                "trees": [c.tree.record() for c in b.support],
                "first_gap": float(g[0]),
                "iterations": len(g) - 1,
                "last_gap": str(g[-1]),
                "mean_bits": float(b.n),
                "h_gain": float(b.h - a.h),
            }
            for a, b, g in roots
        ],
    }


def run(repo, study, dest, work):
    raw, meta = load(study, "train", groups(repo))
    stats, cut, origin = normal(dest)
    if meta["panel_sha256"] != origin:
        raise ValueError("training normalization")
    law = history(raw, cut)
    output = {}
    for arm in ("W", "S", "E", "C"):
        label = key("hepta", 17, arm)
        item, model = restore(dest, "hepta", 17, arm)
        rendered = evaluate(raw, model, stats)
        path = work / (label + ".npy")
        if path.exists():
            np.testing.assert_array_equal(np.load(path, allow_pickle=False), rendered)
        else:
            with path.open("xb") as f:
                np.save(f, rendered, allow_pickle=False)
        table = estimate(law, utility(rendered))
        result = {mode: report(table, mode) for mode in READS}
        if not all(
            result["flex"]["private"] >= item["private"] for item in result.values()
        ):
            raise ArithmeticError("set inclusion")
        output[label] = {
            "weight": item["weight"],
            "panel": digest(rendered),
            "modes": result,
        }
        for mode, entry in result.items():
            print(
                label,
                mode,
                entry["improvement"],
                [len(r["weights"]) for r in entry["support"]],
                flush=True,
            )
    return {
        "train": origin,
        "rows": len(law.b),
        "models": output,
        "code": {
            k: sha(HERE / k)
            for k in (
                "exact.py",
                "trained.py",
                "../policy_tree.py",
                "../recursive_value.py",
                "../outcome.py",
            )
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "work", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    a.work.mkdir(mode=0o700, exist_ok=True)
    save(a.out, run(a.repo, a.study, a.dest, a.work))
