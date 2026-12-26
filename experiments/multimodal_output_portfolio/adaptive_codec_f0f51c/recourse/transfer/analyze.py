"""Run after both original evaluation stages. No rule selection on held data."""

import argparse
import json
import os
from pathlib import Path

import numpy as np
import torch
from assessment import plan_for
from freeze_nine import canonical, digest, verify
from nine_data import batch
from policy_tree import recover
from recursive_value import history
from screen import load
from select_rule import save, sha
from train_nine import key, restore

import decompose as dc

HERE = Path(__file__).resolve().parent


def analyze(repo, study, dest, primary, final):
    lock = json.loads(primary.read_bytes())
    scored = json.loads(final.read_bytes())
    if scored["stage"] != "final" or scored["lock"] != sha(primary):
        raise ValueError("wrong scores")
    index, stats, cut, train = verify(study, repo, dest, lock)
    measured = {key(*k): {} for k in dc.models()}
    for stage in ("train", "final"):
        fitting = stage == "train"
        raw, meta = load(study, stage, index)
        if canonical(meta) != canonical(lock["integrity"][stage]) or (
            not fitting and train & set(raw["actor"])
        ):
            raise ValueError("unknown split")
        law = history(raw, cut)
        data = batch(raw, stats)
        del raw
        for k in dc.models():
            name = key(*k)
            report, model = restore(dest, *k)
            training = report["steps"][-1]
            old = tuple(recover(t) for t in training["plan"])
            target = plan_for(lock["rules"][name]["plans"], "flex")
            folder = "training-grades" if fitting else "final-grades"
            panel = np.load(dest / folder / (name + ".npy"), allow_pickle=False)
            expected = (
                lock["rules"][name]["grades"]
                if fitting
                else scored["grade_digests"][name]
            )
            if digest(panel) != expected:
                raise ArithmeticError("wrong scores")
            result = dc.evaluate(
                law, dc.proxy(data, model), panel, old, target, fitting
            )
            if fitting:
                if abs(result["values"]["fixed"][0] - training["objective"]) > 1e-14:
                    raise ArithmeticError("unstable surrogate")
                end = lock["rules"][name]["plans"]["flex"]["J"]
            else:
                end = scored["details"][name]["flex"]["J"]
            if abs(result["values"]["trained_media"][-1] - end) > 1e-14:
                raise ArithmeticError("unstable delivery")
            measured[name][stage] = result
            print(stage, name, result["replan"], flush=True)
        del data
    changes = {kind: dc.reconcile(measured, kind) for kind in ("hepta", "direct")}
    if (
        abs(changes["hepta"]["mean"]["final"] - scored["contrasts"]["training"]["gain"])
        > 2e-14
    ):
        raise ArithmeticError("different treatment effect")
    return {
        "code": {
            k: sha(HERE / k) for k in ("decompose.py", "analyze.py", "PLAN_ZH.md")
        },
        "primary": sha(primary),
        "final": sha(final),
        "models": measured,
        "difference": changes,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "primary", "final", "out"):
        p.add_argument(k, type=Path)
    a = vars(p.parse_args())
    os.umask(0o077)
    torch.set_num_threads(1)
    path = a.pop("out")
    save(path, analyze(**a))
