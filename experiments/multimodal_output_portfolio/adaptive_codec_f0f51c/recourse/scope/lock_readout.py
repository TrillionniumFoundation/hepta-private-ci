"""Bind the six head-only trials and rendered training policies."""

import argparse
import os
from pathlib import Path

import numpy as np
import torch
from assessment import fit
from blend_rule import SEEDS
from freeze_nine import canonical, digest, normal, verify
from outcome import evaluate
from recursive_value import history
from screen import groups, load
from select_rule import save, sha
from train_nine import restore

import train_readout as train

HERE = Path(__file__).resolve().parent


def keys():
    for seed in SEEDS:
        for arm in ("E", "S"):
            yield seed, arm


def code():
    return {
        **train.code(),
        **{
            f: sha(HERE / f)
            for f in (
                "lock_readout.py",
                "test_scoring.py",
                "score_readout.py",
                "../assessment.py",
                "../outcome.py",
                "../freeze_nine.py",
            )
        },
    }


def info(folder, name, report):
    return {
        k: report[k]
        for k in (
            "rule",
            "cache_wall",
            "cache",
            "cache_bytes",
            "wall",
            "weight",
            "parent",
            "changed",
            "before",
            "after",
        )
    } | {
        "trial": sha(folder / (name + ".json")),
        "steps": len(report["steps"]) - 1,
        "initial": report["steps"][0]["objective"],
        "terminal": report["steps"][-1]["objective"],
        "changes": sum(
            r["plan"] != s["plan"]
            for r, s in zip(report["steps"][1:], report["steps"][:-1], strict=True)
        ),
    }


def freeze(repo, study, dest, folder):
    start = code()
    raw, meta = load(study, "train", groups(repo))
    stats, cut, source = normal(dest)
    if source != meta["panel_sha256"]:
        raise ValueError("different training set")
    law = history(raw, cut)
    data = folder / "training-grades"
    data.mkdir(mode=0o700, exist_ok=True)
    result = {}
    for seed, arm in keys():
        name = train.label(seed, arm)
        parent, _ = restore(dest, "hepta", seed, "W")
        if canonical(parent["training"]) != canonical(meta):
            raise ValueError("training split drift")
        report, model = train.recover(folder, dest, seed, arm)
        table = evaluate(raw, model, stats)
        f = data / (name + ".npy")
        if not f.exists():
            with f.open("xb") as out:
                np.save(out, table, allow_pickle=False)
        np.testing.assert_array_equal(np.load(f, allow_pickle=False), table)
        plans = fit(law, table)
        result[name] = {
            "grades": digest(table),
            "fit": info(folder, name, report),
            "plans": plans,
        }
        print(name, plans["flex"]["J"], flush=True)
    if code() != start:
        raise ValueError("code changed")
    return {
        "train": source,
        "models": result,
        "code": start,
        "normalization": sha(dest / "normalization.npz"),
    }


def validate(repo, study, dest, folder, primary, frozen):
    if (
        code() != frozen["code"]
        or primary["normalization"] != frozen["normalization"]
        or primary["integrity"]["train"]["panel_sha256"] != frozen["train"]
    ):
        raise ValueError("different parent experiment")
    index, stats, cut, actors = verify(study, repo, dest, primary)
    raw, _ = load(study, "train", index)
    law = history(raw, cut)
    for seed, arm in keys():
        name = train.label(seed, arm)
        report, _ = train.recover(folder, dest, seed, arm)
        record = frozen["models"][name]
        scores = np.load(
            folder / "training-grades" / (name + ".npy"), allow_pickle=False
        )
        if (
            record["grades"] != digest(scores)
            or record["plans"] != fit(law, scores)
            or info(folder, name, report) != record["fit"]
            or report["parent"]
            != primary["rules"][f"hepta-{seed}-W"]["training"]["weight"]
        ):
            raise ValueError("changed candidate")
    return index, stats, cut, actors


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "folder", "out"):
        p.add_argument(k, type=Path)
    a = vars(p.parse_args())
    torch.set_num_threads(1)
    os.umask(0o077)
    path = a.pop("out")
    save(path, freeze(**a))
