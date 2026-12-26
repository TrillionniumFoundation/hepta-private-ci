"""Fit from rendered training outcomes and bind the full study before any final evaluation."""

import argparse
import hashlib
import json
import os
from pathlib import Path

import numpy as np
import torch
from select_rule import save, sha

import assessment as ev
import nine_data as nd
import recursive_value as rv
import screen
from outcome import evaluate
from train_nine import HERE, STEPS, WARM, key, restore, version


def code():
    return {
        **version(),
        **{
            k: sha(HERE / k)
            for k in (
                "freeze_nine.py",
                "assessment.py",
                "outcome.py",
                "score_nine.py",
                "test_assessment.py",
                "test_delivery.py",
                "test_tree.py",
                "test_generator.py",
                "../blend/blend_rule.py",
                "../formation/market.py",
            )
        },
    }


def canonical(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False)


def digest(y):
    h = hashlib.sha256()
    h.update(np.asarray(y.shape, dtype="<u8").tobytes())
    h.update(np.ascontiguousarray(y, dtype="<f8").tobytes())
    return h.hexdigest()


def normal(dest):
    with np.load(dest / "normalization.npz", allow_pickle=False) as z:
        return (z["mean"], z["sd"]), z["cut"].tolist(), str(z["source"])


def summarize(report):
    logs = report["steps"]
    pre = report["pretraining"]
    if (report["updates"] == 0) != (pre is not None) or len(logs) != report[
        "updates"
    ] + 1:
        raise ValueError("wrong steps")
    if pre is not None and pre["updates"] != WARM:
        raise ValueError("wrong warm start")
    if len(logs) not in (1, STEPS + 1):
        raise ValueError("missing updates")
    result = {
        k: report[k]
        for k in ("origin", "weight", "name", "updates", "first_gradient", "time")
    }
    result.update(
        {
            "warm": pre,
            "endpoints": [
                [r["objective"], r["supervised"]] for r in (logs[0], logs[-1])
            ],
            "switches": sum(t["switched"] for t in logs),
            "certificates": sum(t.get("certificate", False) for t in logs),
            "forward_seconds": sum(t["forward_seconds"] for t in logs),
            "solve_seconds": sum(t["solve_seconds"] for t in logs),
            "replay_seconds": sum(t["replay_seconds"] for t in logs[:-1]),
            "total_backward_states": [
                sum(t["states_by_path"][i] for t in logs[:-1]) for i in range(5)
            ],
            "worst_replay_deviation": max(
                (t["replay_deviation"] for t in logs[:-1]), default=0.0
            ),
            "explicit_zeros": sum(t["explicit_zero_parameters"] for t in logs[:-1]),
        }
    )
    return result


def freeze(repo, study, dest):
    torch.set_num_threads(1)
    hashes = code()
    group = screen.groups(repo)
    integrity = {}
    used = set()
    for stage in ("validation", "final", "train"):
        raw, screening = screen.load(study, stage, group)
        if used.intersection(set(raw["actor"])):
            raise ValueError("overlapping groups")
        used.update(raw["actor"])
        integrity[stage] = screening
        if stage != "train":
            del raw
    stats, cut, source = normal(dest)
    if source != integrity["train"]["panel_sha256"] or cut != rv.thresholds(raw):
        raise ValueError("wrong training moments")
    for a, b in zip(stats, nd.normal(raw), strict=True):
        np.testing.assert_array_equal(a, b)
    law = rv.history(raw, cut)
    calibration = dest / "training-grades"
    calibration.mkdir(mode=0o700, exist_ok=True)
    rules = {}
    for model_id in ev.names():
        name = key(*model_id)
        report, model = restore(dest, *model_id)
        if canonical(report["training"]) != canonical(integrity["train"]):
            raise ValueError("wrong training data")
        grades = evaluate(raw, model, stats)
        path = calibration / (name + ".npy")
        if not path.exists():
            with path.open("xb") as file:
                np.save(file, grades, allow_pickle=False)
        np.testing.assert_array_equal(np.load(path, allow_pickle=False), grades)
        plans = ev.fit(law, grades)
        rules[name] = {
            "fit": sha(dest / (name + ".json")),
            "training": summarize(report),
            "grades": digest(grades),
            "plans": plans,
        }
        print(name, round(plans["flex"]["J"], 9), flush=True)
    if hashes != code():
        raise ValueError("changed evaluation")
    return {
        "code": hashes,
        "normalization": sha(dest / "normalization.npz"),
        "cut": cut,
        "integrity": integrity,
        "rules": rules,
        "torch": str(torch.__version__),
    }


def verify(study, repo, dest, lock):
    if (
        code() != lock["code"]
        or sha(dest / "normalization.npz") != lock["normalization"]
        or str(torch.__version__) != lock["torch"]
    ):
        raise ValueError("foreign study")
    group = screen.groups(repo)
    stats, cut, _ = normal(dest)
    raw, info = screen.load(study, "train", group)
    if (
        canonical(info) != canonical(lock["integrity"]["train"])
        or cut != lock["cut"]
        or cut != rv.thresholds(raw)
    ):
        raise ValueError("training changed")
    law = rv.history(raw, cut)
    for model_id in ev.names():
        name = key(*model_id)
        item = lock["rules"][name]
        if sha(dest / (name + ".json")) != item["fit"]:
            raise ValueError("different trial")
        report, _ = restore(dest, *model_id)
        file = dest / "training-grades" / (name + ".npy")
        grades = np.load(file, allow_pickle=False)
        if (
            summarize(report) != item["training"]
            or digest(grades) != item["grades"]
            or ev.fit(law, grades) != item["plans"]
        ):
            raise ValueError("different fitted policy")
    return group, stats, cut, set(raw["actor"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for item in ("repo", "study", "dest", "lock"):
        p.add_argument(item, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    save(a.lock, freeze(a.repo, a.study, a.dest))
