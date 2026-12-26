"""Blinded study of a one-coordinate intervention after the final linear projection."""

import argparse
import json
import os
import time
from pathlib import Path

import assessment as ev
import nine_data as nd
import numpy as np
import torch
from blend_rule import SEEDS
from freeze_nine import canonical, digest, verify
from recursive_value import branch, estimate, history
from screen import load
from select_rule import sha
from train_nine import key, restore

from sweep import DEN, GOALS, Problem

HERE = Path(__file__).resolve().parent
FAMILIES = (("hepta", "E"), ("hepta", "W"), ("direct", "E"))


def code():
    return {
        p: sha(HERE / p)
        for p in ("sweep.py", "test_sweep.py", "study.py", "PLAN_ZH.md")
    }


def write(path, records):
    with path.open("x") as f:
        f.write(
            json.dumps(records, sort_keys=True, allow_nan=False, separators=(",", ":"))
            + "\n"
        )


@torch.no_grad()
def generate(model, x, chunk=96):
    logits = np.full((len(x), 5, 9), np.nan)
    for i in range(0, len(x), chunk):
        seg = torch.as_tensor(x[i : i + chunk], dtype=nd.T)
        for rows, nodes, text, *_ in model(seg):
            logits[rows + i, nodes] = text.cpu().numpy()
    if not np.isfinite(logits).all():
        raise ValueError("features")
    return logits


def record(obj):
    start = time.perf_counter()
    picked, lines = obj.search()
    duration = time.perf_counter() - start
    original = ev.summary(obj.law, ev.utility(obj.grades), obj.grades, obj.original)
    results = {}
    for label, v in picked.items():
        out = obj.apply(v["class"], v["k"])
        fresh = ev.fit(obj.law, out)["flex"]
        hold = ev.summary(obj.law, ev.utility(out), out, obj.original)

        fixed = branch(estimate(obj.law, ev.utility(out)), obj.original)[0]
        np.testing.assert_allclose(
            v["scores"], [hold["quality"][0], fixed, fresh["J"]], rtol=0, atol=1.4e-12
        )
        results[label] = {
            **v,
            "rule": fresh,
            "accuracy_old_tree": hold["quality"][0],
            "old_tree_fit": fixed,
            "old_tree_raw": hold["J"],
            "changed": int(np.sum(out[..., 0] != obj.grades[..., 0])),
            "grades": digest(out),
        }
    return {
        "initial": original,
        "search_seconds": duration,
        "lines": digest(lines),
        "logits": digest(obj.logits),
        "results": results,
    }


def execute(repo, study, dest, main, score, locked):
    start = code()
    base = json.loads(main.read_bytes())
    group, stats, cut, known = verify(study, repo, dest, base)
    if score is None and locked is None:
        stage = "train"
        first = None
    elif score is not None and locked is not None:
        first = json.loads(locked.read_bytes())
        ref = json.loads(score.read_bytes())
        stage = ref["stage"]
        if (
            stage not in ("validation", "final")
            or first["main"] != sha(main)
            or ref["lock"] != sha(main)
            or first["code"] != start
            or first["den"] != DEN
        ):
            raise ValueError("unbound reference")
    else:
        raise ValueError("both frozen policy and reference required for scoring")
    raw, meta = load(study, stage, group)
    if canonical(meta) != canonical(base["integrity"][stage]) or (
        stage != "train" and known & set(raw["actor"])
    ):
        raise ValueError("split")
    law = history(raw, cut)
    x, allowed = nd.paired(raw, stats)
    target = np.tile(raw["script"], 2)
    output = {
        "main": sha(main),
        "stage": stage,
        "code": start,
        "den": DEN,
        "models": {},
    }
    if first is not None:
        output.update(frozen=sha(locked), parent=sha(score), summary={})
    for kind, arm in FAMILIES:
        series = {t: [] for t in ("initial", *GOALS)}
        for seed in SEEDS:
            name = key(kind, seed, arm)
            trial = base["rules"][name]
            path = (
                dest
                / (("training" if first is None else stage) + "-grades")
                / (name + ".npy")
            )
            grades = np.load(path, allow_pickle=False)
            if digest(grades) != (
                trial["grades"] if first is None else ref["grade_digests"][name]
            ):
                raise ValueError("changed grade panel")
            report, model = restore(dest, kind, seed, arm)
            if report["weight"] != trial["training"]["weight"]:
                raise ValueError("different weights")
            plan = ev.plan_for(trial["plans"], "flex")
            logits = generate(model, x)
            obj = Problem(law, logits, allowed, target, grades, plan)
            if first is None:
                saved = record(obj)
                output["models"][name] = saved
                print(
                    name,
                    round(saved["search_seconds"], 3),
                    [
                        (
                            j,
                            v["class"],
                            v["k"],
                            round(v["rule"]["J"] - trial["plans"]["flex"]["J"], 9),
                        )
                        for j, v in saved["results"].items()
                    ],
                    flush=True,
                )
            else:
                chosen = first["models"][name]["results"]
                logs = {}
                for lab, entry in series.items():
                    y = grades
                    route = plan
                    if lab != "initial":
                        item = chosen[lab]
                        y = obj.apply(item["class"], item["k"])
                        route = ev.plan_for({"flex": item["rule"]}, "flex")
                    row = ev.summary(law, ev.utility(y), y, route)
                    hold = ev.summary(law, ev.utility(y), y, plan)
                    logs[lab] = {
                        **row,
                        "old_tree": hold["J"],
                        "old_tree_accuracy": hold["quality"][0],
                        "grades": digest(y),
                    }
                    entry.append((row, ev.by_actor(law, y, route)))
                if (
                    abs(logs["initial"]["J"] - ref["details"][name]["flex"]["J"])
                    > 1e-14
                ):
                    raise ArithmeticError("wrong original")
                output["models"][name] = logs
                print(name, [(t, row["J"]) for t, row in logs.items()], flush=True)
        if first is not None:
            output["summary"][kind + "-" + arm] = compare(law, series)
    if code() != start:
        raise ValueError("protocol changed")
    return output


def compare(law, series):
    n = len(np.unique(law.actor))
    w = ev.draws(n)
    avg = {}
    values = {}
    for label, entries in series.items():
        avg[label] = {
            k: np.mean([r[k] for r, _ in entries], axis=0).tolist()
            for k in (
                "J",
                "quality",
                "weakest",
                "mean_credits",
                "mean_bits",
                "mean_purchases",
            )
        }
        estimates = [
            np.concatenate([ev.nonlinear(s, rows) for rows in np.array_split(w, 8)])
            for _, s in entries
        ]
        values[label] = np.mean(estimates, axis=0)
        if abs(values[label][0] - avg[label]["J"]) > 1e-14:
            raise ArithmeticError("resampling failed")
    contrasts = {}
    for label in series:
        if label == "joint":
            continue
        d = values["joint"] - values[label]
        contrasts[label] = {
            "gain": float(d[0]),
            "paired_interval": np.quantile(d[1 + n :], [0.025, 0.975]).tolist(),
            "leave_one_range": [float(d[1 : 1 + n].min()), float(d[1 : 1 + n].max())],
        }
    return {"means": avg, "contrasts": contrasts}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "main", "out"):
        p.add_argument(k, type=Path)
    p.add_argument("--score", type=Path)
    p.add_argument("--locked", type=Path)
    a = vars(p.parse_args())
    os.umask(0o077)
    torch.set_num_threads(1)
    out = a.pop("out")
    write(out, execute(**a))
