"""Paired comparisons of the frozen reserve policies under common exogenous interruptions."""

import argparse
import json
import os
from pathlib import Path

import assessment as ev
import numpy as np
import torch
from blend_rule import SEEDS
from freeze_nine import canonical, digest, verify
from outcome import utility
from recursive_value import history, trace
from screen import load
from select_rule import save, sha

import freeze_guard as fg
import guard as gd
import outage
import train_guard as tg

ARMS = ("S", "E", "M", "MR", "P", "G")
PAIRS = tuple((a, b) for a in ("M", "P", "G") for b in ("S", "E")) + (
    ("G", "P"),
    ("MR", "M"),
    ("M", "G"),
    ("E", "S"),
)
METRICS = (
    "quality",
    "weakest",
    "mean_net",
    "mean_credits",
    "mean_bits",
    "mean_purchases",
)


def check(study, repo, dest, primary, folder, lock):
    original = json.loads(primary.read_bytes())
    index, stats, cut, used = verify(study, repo, dest, original)
    raw, _ = load(study, "train", index)
    law = history(raw, cut)
    fg.recheck(dest, folder, primary, lock, law)
    return index, stats, cut, used, original


def plan(name, arm, original, lock):
    k = "repriced" if arm == "MR" else "flex"
    spec = original if arm in ("S", "E") else lock
    return ev.plan_for(spec["rules"][name]["plans"], k)


def estimate(law, grades, policy, w):
    u = utility(grades)
    m, s, c = ev.by_actor(law, grades, policy)
    _, early, _ = ev.by_actor(law, grades, gd.STOP)
    data = (m, s, early, c)
    mat = np.concatenate([outage.curve(data, part) for part in np.array_split(w, 8)])
    exact = outage.exact(data)
    np.testing.assert_allclose(mat[0], list(map(float, exact)), rtol=0, atol=2e-14)
    a = ev.summary(law, u, grades, policy)
    b = ev.summary(law, u, grades, gd.STOP)
    rows = {}
    for label, p in fg.REGIMES.items():
        row = {
            k: ((1 - p) * np.array(a[k]) + p * np.array(b[k])).tolist() for k in METRICS
        }
        mixed = (1 - p) * u + p * u[:, :1]
        stats = trace(law, mixed, policy, price=(1 - p) * outage.PRICE)[0]
        row["J"] = stats["J"]
        row["ce"] = stats["ce"]
        if abs(row["J"] - np.polynomial.polynomial.polyval(p, mat[0])) > 2e-14:
            raise ArithmeticError("interruption")
        rows[label] = row
    return rows, mat


def avg(rows):
    return {
        m: {k: np.mean([r[m][k] for r in rows], axis=0).tolist() for k in rows[0][m]}
        for m in fg.REGIMES
    }


def comparison(a, b, n):
    d = a - b
    result = {}
    for label, p in fg.REGIMES.items():
        shift = np.polynomial.polynomial.polyval(p, d.T)
        jk = shift[1 : n + 1]
        paired = shift[n + 1 :]
        result[label] = {
            "J": float(shift[0]),
            "paired": np.quantile(paired, [0.025, 0.975]).tolist(),
            "leave_one": [float(jk.min()), float(jk.max())],
            "positive": int((paired > 0).sum()),
        }
    return result


def assess(
    study, dest, primary, folder, new, score, stage, index, stats, cut, used, original
):
    lock = json.loads(new.read_bytes())
    ref = json.loads(score.read_bytes())
    if ref["stage"] != stage or ref["lock"] != sha(primary):
        raise ValueError("original study")
    raw, info = load(study, stage, index)
    if set(raw["actor"]) & used or canonical(info) != canonical(
        original["integrity"][stage]
    ):
        raise ValueError("overlapping split")
    used.update(raw["actor"])
    law = history(raw, cut)
    n = len(np.unique(law.actor))
    w = ev.draws(n)
    means = {}
    details = {}
    estimates = {}
    grades = {}
    checks = {}
    for trial in tg.tasks():
        name = tg.name(*trial)
        report, model = tg.recover(dest, folder, primary, *trial)
        if report["weight"] != lock["rules"][name]["summary"]["weight"]:
            raise ValueError("model")
        grades[name] = fg.render(folder / (stage + "-grades"), name, raw, model, stats)
        checks[name] = digest(grades[name])
        print(stage, name, checks[name][:12], flush=True)
    tests = {}
    for kind in ("hepta", "direct"):
        for arm in ARMS:
            rows = []
            matrices = []
            for seed in SEEDS:
                name = f"{kind}-{seed}-" + ("M" if arm == "MR" else arm)
                policy = plan(name, arm, original, lock)
                if arm in ("S", "E"):
                    grades[name] = fg.load_panel(
                        dest / (stage + "-grades") / (name + ".npy")
                    )
                    checks[name] = digest(grades[name])
                    if checks[name] != ref["grade_digests"][name]:
                        raise ValueError("old grades")
                summary, mat = estimate(law, grades[name], policy, w)
                if (
                    arm in ("S", "E")
                    and abs(
                        summary["ordinary"]["J"] - ref["details"][name]["flex"]["J"]
                    )
                    > 1e-14
                ):
                    raise ArithmeticError("baseline")
                details[f"{kind}-{seed}-{arm}"] = {
                    k: t["J"] for k, t in summary.items()
                }
                rows.append(summary)
                matrices.append(mat)
            tag = kind + "-" + arm
            means[tag] = avg(rows)
            estimates[tag] = np.mean(matrices, axis=0)
        for a, b in PAIRS:
            tests[kind + "-" + a + "-" + b] = comparison(
                estimates[kind + "-" + a], estimates[kind + "-" + b], n
            )
    for arm in ARMS:
        tests["dynamics-" + arm] = comparison(
            estimates["hepta-" + arm], estimates["direct-" + arm], n
        )
    if lock["code"] != fg.code():
        raise ValueError("code changed")
    return {
        "stage": stage,
        "people": n,
        "rows": len(law.actor),
        "lock": sha(new),
        "source": sha(score),
        "means": means,
        "J_by_trial": details,
        "contrasts": tests,
        "grade_digests": checks,
        "replicates": ev.DRAWS,
        "draw_seed": ev.DRAW_SEED,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for label in (
        "repo",
        "study",
        "dest",
        "primary",
        "folder",
        "new",
        "validation",
        "final",
        "out",
    ):
        parser.add_argument(label, type=Path)
    a = parser.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    locked = json.loads(a.new.read_bytes())
    data = check(a.study, a.repo, a.dest, a.primary, a.folder, locked)
    scores = {}
    for stage in ("validation", "final"):
        if json.loads(a.new.read_bytes()) != locked:
            raise ValueError("lock changed")
        scores[stage] = assess(
            a.study, a.dest, a.primary, a.folder, a.new, getattr(a, stage), stage, *data
        )
    save(a.out, scores)
