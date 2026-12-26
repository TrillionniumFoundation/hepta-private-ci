"""Freeze the measured training outcomes and their dispatch rules before new evaluations."""

import argparse
import json
import os
from pathlib import Path

import assessment as ev
import numpy as np
import torch
from freeze_nine import canonical, digest, verify
from outcome import evaluate, utility
from recursive_value import history
from screen import load
from select_rule import save, sha

import guard as gd
import train_guard as tg

HERE = Path(__file__).resolve().parent
REGIMES = {"ordinary": 0.0, "stress": gd.PROB, "outage": 1.0}


def code():
    return {
        **tg.code(),
        **{
            k: sha(HERE / k) for k in ("freeze_guard.py", "score_guard.py", "outage.py")
        },
    }


def load_panel(path):
    return np.load(path, allow_pickle=False)


def render(directory, label, raw, model, stats):
    directory.mkdir(mode=0o700, exist_ok=True)
    path = directory / (label + ".npy")
    grades = evaluate(raw, model, stats)
    if not path.exists():
        with path.open("xb") as f:
            np.save(f, grades, allow_pickle=False)
    np.testing.assert_array_equal(load_panel(path), grades)
    return grades


def training_summary(report, arm):
    logs = report["history"]
    allsteps = logs[:-1]
    if [r["index"] for r in logs] != list(range(tg.STEPS + 1)):
        raise ValueError("step sequence")
    item = {
        k: report[k] for k in ("trial", "parent", "weight", "cpu", "wall", "deviation")
    }
    item["trajectory"] = {
        k: [r[k] for r in logs] for k in ("online", "offline", "stress", "supervised")
    }
    if max(item["deviation"]) > 1.2e-12:
        raise ValueError("full replay")
    if arm in ("P", "G"):
        item["projections"] = [r["projection"] for r in allsteps]
        if any((r["initial_dot"] < 0) != (r["projection"] > 0) for r in allsteps):
            raise ValueError("wrong projection")
    if arm == "G":
        item["scales"] = [r["scale"] for r in allsteps]
        for a, b in zip(allsteps, logs[1:], strict=True):
            checks = a["acceptance"]
            if [t[0] for t in checks] != list(gd.STEPSIZES[: len(checks)]):
                raise ValueError("backtracking order")
            feasible = [
                s
                for s, n, f in checks
                if n >= a["online"] - gd.TOL and f >= a["offline"] - gd.TOL
            ]
            if (
                feasible != ([a["scale"]] if a["scale"] else [])
                or (not feasible and len(checks) != len(gd.STEPSIZES))
                or (feasible and feasible[-1] != checks[-1][0])
                or min(b["online"] - a["online"], b["offline"] - a["offline"])
                < -1.2e-12
            ):
                raise ValueError("guard")
    return item


def rule(law, grades, arm):
    u = utility(grades)
    plans = ev.fit(law, grades)
    result = {}
    for m, p in (("flex", 0.0), ("repriced", gd.PROB)):
        if m == "repriced" and arm != "M":
            continue
        optimum, _, policy = gd.mix(law, u, p)
        row = {k: gd.mix(law, u, v, policy)[0] for k, v in REGIMES.items()}
        if m == "flex" and (
            abs(optimum - plans[m]["J"]) > 1e-14 or policy != ev.plan_for(plans, m)
        ):
            raise ArithmeticError("tree")
        if abs(row["outage"] - plans["now"]["J"]) > 1e-14:
            raise ArithmeticError("initial")
        result[m] = {"smoothed": row, "nodes": [t.record() for t in policy]}
    return result


def one(folder, primary, law, grades, report, trial):
    arm = trial[2]
    label = tg.name(*trial)
    return {
        "log": sha(folder / (label + ".json")),
        "primary": sha(primary),
        "summary": training_summary(report, arm),
        "grades": digest(grades),
        "plans": rule(law, grades, arm),
    }


def recheck(dest, folder, primary, lock, law):
    if (
        lock["primary"] != sha(primary)
        or lock["code"] != code()
        or set(lock["rules"]) != {tg.name(*t) for t in tg.tasks()}
    ):
        raise ValueError("different experiments")
    for trial in tg.tasks():
        label = tg.name(*trial)
        report, _ = tg.recover(dest, folder, primary, *trial)
        grades = load_panel(folder / "training-grades" / (label + ".npy"))
        if canonical(one(folder, primary, law, grades, report, trial)) != canonical(
            lock["rules"][label]
        ):
            raise ValueError("changed training evidence")


def run(repo, study, dest, primary, folder):
    initial = code()
    original = json.loads(primary.read_bytes())
    index, stats, cut, _ = verify(study, repo, dest, original)
    raw, meta = load(study, "train", index)
    if canonical(meta) != canonical(original["integrity"]["train"]):
        raise ValueError("training")
    law = history(raw, cut)
    rules = {}
    for trial in tg.tasks():
        label = tg.name(*trial)
        report, net = tg.recover(dest, folder, primary, *trial)
        grades = render(folder / "training-grades", label, raw, net, stats)
        rules[label] = one(folder, primary, law, grades, report, trial)
        print(
            label,
            digest(grades)[:12],
            rules[label]["plans"]["flex"]["smoothed"],
            flush=True,
        )
    lock = {
        "primary": sha(primary),
        "rules": rules,
        "code": initial,
        "regimes": REGIMES,
    }
    recheck(dest, folder, primary, lock, law)
    return lock


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for label in ("repo", "study", "dest", "primary", "folder", "out"):
        parser.add_argument(label, type=Path)
    args = vars(parser.parse_args())
    os.umask(0o077)
    torch.set_num_threads(1)
    save(args.pop("out"), run(**args))
