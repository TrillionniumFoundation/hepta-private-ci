"""Aggregate actor-paired checks of the matched optimization runs. No per-user export."""

import argparse
import json
import os
from pathlib import Path

import numpy as np
from blend_rule import SEEDS
from encoder import FINISH, ROOTS
from market import by_person, judge, policies, rescore
from select_rule import CORPORA, save, sha

import recursion as rr
from updates import ARMS, HERE, STEPS, version

METHODS = ("deployed", "initial", "immediate", "zero", "proxy")


def read(dest, key, stage):
    path = dest / f"{key}.json"
    info = json.loads(path.read_bytes())
    fit = dest / f"{key}.pt"
    if (
        info["code"] != version()
        or sha(fit) != info["weight"]
        or key != f"{info['corpus']}-{info['seed']}-{info['arm']}"
    ):
        raise ValueError("unexpected model")
    file = dest / f"{key}-{stage}.npz"
    with np.load(file, allow_pickle=False) as z:
        if (
            z["fit"] != sha(path)
            or z["weight"] != sha(fit)
            or z["render"] != sha(HERE / "rendered.py")
        ):
            raise ValueError("invalid rendered panel")
        hist = rr.History(z["actor"], z["b"], z["z"])
        return info, hist, z["util"], sha(file)


def review(info):
    log = info["log"]
    if len(log) != (1 if info["arm"] == "W" else STEPS + 1):
        raise ArithmeticError("update count")
    diffs = [
        r["previous_branch"] - v["objective"]
        for r, v in zip(log[1:], log[:-1], strict=True)
    ]
    if any(
        r["certified"] != (d > rr.GAP + 1e-14)
        for r, d in zip(log[1:], diffs, strict=True)
    ):
        raise ArithmeticError("counterfactual improvement")
    if any(r["objective"] < r["previous_branch"] - rr.GAP - 1e-14 for r in log):
        raise ArithmeticError("DP solve")
    return {
        "weight": info["weight"],
        "origin": info["origin"],
        "seconds": info["seconds"],
        "first_gradient": info["initial_grad"],
        "certified_steps": sum(r["certified"] for r in log),
        "switches": sum(r["change"] for r in log),
        "min_old_rule_delta": min(diffs) if diffs else None,
        "rule_gain": sum(r["objective"] - r["previous_branch"] for r in log),
        "first_last_J": [log[i]["objective"] for i in (0, -1)],
        "first_last_S": [log[i]["supervised"] for i in (0, -1)],
        "widths": [[r.width for r in policies(log[i]["plan"])] for i in (0, -1)],
        "adjoint_entries": [
            min(r["active"] for r in log),
            max(r["active"] for r in log),
        ],
    }


def weights(n):
    random = np.random.default_rng(520187)
    w = random.multinomial(n, [1 / n] * n, size=10000) / n
    return np.vstack((np.full((1, n), 1 / n), (1 - np.eye(n)) / (n - 1), w))


def interval(d, n):
    return {
        "gain": float(d[0]),
        "leave_one_range": [float(d[1 : n + 1].min()), float(d[1 : n + 1].max())],
        "paired_interval": np.quantile(d[n + 1 :], [0.025, 0.975]).tolist(),
        "draws_positive": int((d[n + 1 :] > 0).sum()),
    }


def run(dest, name):
    scores = {}
    runs = {}
    first = None
    models = {}
    people = None
    for seed in SEEDS:
        base = None
        initial = None
        for arm in ARMS:
            key = f"{name}-{seed}-{arm}"
            m, tr, u, f1 = read(dest, key, "train")
            m2, h, y, f2 = read(dest, key, "final")
            if set(tr.actor) & set(h.actor) or m != m2:
                raise ValueError("wrong split")
            if first is None:
                first = h, tr
                people = len(np.unique(h.actor))
                w = weights(people)
            for x, z in zip((h, tr), first, strict=True):
                for attr in ("actor", "b", "z"):
                    np.testing.assert_array_equal(getattr(x, attr), getattr(z, attr))
            deployed = rr.policy(tr, u)
            if arm == "W":
                initial = deployed
                base = m["origin"]
            if base != m["origin"]:
                raise ArithmeticError("wrong warm start")
            plans = {
                "deployed": deployed,
                "initial": initial,
                "immediate": (FINISH,) * ROOTS,
                "zero": rr.policy(tr, u, mode=0),
                "proxy": policies(m["log"][-1]["plan"]),
            }
            data = h.panel(y)
            report = review(m)
            report.update(
                {
                    "panels": [f1, f2],
                    "plan": [r.record() for r in deployed],
                    "scores": {},
                }
            )
            for k, c in plans.items():
                row = judge(data, c)
                report["scores"][k] = row
                parts = by_person(data, c)
                values = rescore(parts, w)
                if abs(values[0] - row["J"]) > 1e-14:
                    raise ArithmeticError("mismatched score")
                scores.setdefault((arm, k), []).append(values)
            models.setdefault(m["weight"], []).append(key)
            runs[key] = report
    agg = {}
    for (arm, k), v in scores.items():
        agg[arm, k] = np.mean(v, axis=0)
    metrics = {}
    for arm in ARMS:
        members = [runs[f"{name}-{s}-{arm}"] for s in SEEDS]
        means = {
            k: {
                q: float(np.mean([m["scores"][k][q] for m in members]))
                for q in ("J", "ce", "purchase_rate", "mean_width")
            }
            for k in METHODS
        }
        metrics[arm] = {
            "test": means,
            "certified_steps": sum(r["certified_steps"] for r in members),
            "switches": sum(r["switches"] for r in members),
            "min_old_rule_delta": min(r["min_old_rule_delta"] for r in members)
            if arm != "W"
            else None,
            "mean_train_delta": float(
                np.mean([r["first_last_J"][1] - r["first_last_J"][0] for r in members])
            ),
            "mean_rule_gain": float(np.mean([r["rule_gain"] for r in members])),
        }

    def diff(a, b):
        return interval(agg[a] - agg[b], people)

    primary = {a: diff(("E", "deployed"), (a, "deployed")) for a in ARMS if a != "E"}
    diag = {a: {k: diff((a, "deployed"), (a, k)) for k in METHODS[1:]} for a in ARMS}
    matched = {k: diff(("E", k), ("S", k)) for k in METHODS[1:]}
    return {
        "corpus": name,
        "speakers": people,
        "requests_per_model": len(first[0].actor),
        "metrics": metrics,
        "E_minus": primary,
        "same_method_E_minus_S": matched,
        "deployed_minus": diag,
        "runs": runs,
        "identical_checkpoints": [v for v in models.values() if len(v) > 1],
    }


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("dest", type=Path)
    a.add_argument("name", choices=CORPORA)
    a.add_argument("output", type=Path)
    args = a.parse_args()
    os.umask(0o077)
    report = run(args.dest, args.name)
    save(
        args.output,
        {
            "version": {
                **version(),
                "rendered.py": sha(HERE / "rendered.py"),
                "compare.py": sha(HERE / "compare.py"),
            },
            **report,
        },
    )
    for arm, row in report["metrics"].items():
        print(arm, row["test"]["deployed"], row["switches"])
    print(report["E_minus"])
