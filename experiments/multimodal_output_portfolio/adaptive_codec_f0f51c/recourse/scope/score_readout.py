"""Evaluate head-only candidates alongside the original frozen full-network trials."""

import argparse
import json
import os
from pathlib import Path

import assessment as ev
import numpy as np
import torch
from blend_rule import SEEDS
from freeze_nine import canonical, digest
from outcome import evaluate
from recursive_value import history
from screen import load
from select_rule import save, sha
from train_nine import key

import lock_readout as study_lock
import train_readout as training

PAIRS = {
    "E-S": ("head-E", "head-S"),
    "E-full": ("head-E", "full-E"),
    "S-full": ("head-S", "full-S"),
    "E-W": ("head-E", "parent"),
    "S-W": ("head-S", "parent"),
}


def resample(law, tables):
    n = len(np.unique(law.actor))
    w = ev.draws(n)
    samples = {}
    details = {}
    for label, rows in tables.items():
        if len(rows) != len(SEEDS):
            raise ValueError("incomplete seed set")
        series = []
        selection = []
        for grades, plan in rows:
            stats = ev.by_actor(law, grades, plan)
            result = np.concatenate(
                [ev.nonlinear(stats, part) for part in np.array_split(w, 8)]
            )
            values = ev.summary(law, ev.utility(grades), grades, plan)
            if abs(values["J"] - result[0]) > 1e-14:
                raise ArithmeticError("weighting")
            series.append(result)
            selection.append(values)
        samples[label] = np.mean(series, axis=0)
        details[label] = {
            "per_seed": selection,
            "mean": {
                field: np.mean([t[field] for t in selection], axis=0).tolist()
                for field in (
                    "J",
                    "ce",
                    "quality",
                    "weakest",
                    "mean_credits",
                    "mean_bits",
                    "mean_purchases",
                )
            },
        }
    tests = {}
    for name, (a, b) in PAIRS.items():
        d = samples[a] - samples[b]
        tests[name] = {
            "gain": float(d[0]),
            "paired_interval": np.quantile(d[n + 1 :], [0.025, 0.975]).tolist(),
            "leave_one_range": [float(d[1 : n + 1].min()), float(d[1 : n + 1].max())],
        }
    return details, tests


def run(repo, study, dest, folder, main, locked, reference):
    parent = json.loads(main.read_bytes())
    frozen = json.loads(locked.read_bytes())
    previous = json.loads(reference.read_bytes())
    if previous["lock"] != sha(main) or previous["stage"] not in (
        "validation",
        "final",
    ):
        raise ValueError("unbound reference")
    index, stats, cut, known = study_lock.validate(
        repo, study, dest, folder, parent, frozen
    )
    stage = previous["stage"]
    raw, meta = load(study, stage, index)
    if known & set(raw["actor"]) or canonical(meta) != canonical(
        parent["integrity"][stage]
    ):
        raise ValueError("wrong group")
    law = history(raw, cut)
    buckets = {k: [] for k in ("head-E", "head-S", "full-E", "full-S", "parent")}
    hashes = {}
    observations = {}
    grade_dir = folder / (stage + "-grades")
    grade_dir.mkdir(mode=0o700, exist_ok=True)
    for seed in SEEDS:
        for arm in ("E", "S", "W"):
            name = key("hepta", seed, arm)
            scores = np.load(
                dest / (stage + "-grades") / (name + ".npy"), allow_pickle=False
            )
            if digest(scores) != previous["grade_digests"][name]:
                raise ValueError("changed reference")
            label = "parent" if arm == "W" else "full-" + arm
            buckets[label].append(
                (scores, ev.plan_for(parent["rules"][name]["plans"], "flex"))
            )
            if arm == "W":
                continue
            name = training.label(seed, arm)
            _, model = training.recover(folder, dest, seed, arm)
            grades = evaluate(raw, model, stats)
            f = grade_dir / (name + ".npy")
            if not f.exists():
                with f.open("xb") as out:
                    np.save(out, grades, allow_pickle=False)
            np.testing.assert_array_equal(np.load(f, allow_pickle=False), grades)
            hashes[name] = digest(grades)
            plans = frozen["models"][name]["plans"]
            observations[name] = ev.split_summary(law, grades, plans)
            buckets["head-" + arm].append((grades, ev.plan_for(plans, "flex")))
            print(name, observations[name]["flex"]["J"], flush=True)
    details, tests = resample(law, buckets)
    for label, arm in (("parent", "W"), ("full-E", "E"), ("full-S", "S")):
        for k, x in details[label]["mean"].items():
            np.testing.assert_allclose(
                x, previous["means"]["hepta-" + arm]["flex"][k], rtol=0, atol=2e-14
            )
    return {
        "stage": stage,
        "frozen": sha(locked),
        "reference": sha(reference),
        "hashes": hashes,
        "details": observations,
        "feedback": details,
        "contrasts": tests,
        "pairs": PAIRS,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "folder", "main", "locked", "reference", "out"):
        p.add_argument(k, type=Path)
    a = vars(p.parse_args())
    torch.set_num_threads(1)
    os.umask(0o077)
    path = a.pop("out")
    save(path, run(**a))
