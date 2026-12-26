"""Replay frozen allocations on independent actor blocks, integrating the private draw exactly."""

import argparse
import json
import math
import os
from pathlib import Path

import assessment as ev
import numpy as np
import outage
import torch
from blend_rule import SEEDS, sample_weights
from freeze_nine import canonical
from outcome import actual, utility
from policy_tree import MENU
from recursive_value import history
from screen import load
from select_rule import sha

import freeze_hedge as fh
from market_joint import ARMS, BILL, TASKS, UNIT, decode, reference, route, worst

SCENARIOS = (("ordinary", 0.0), ("stress", 0.25), ("outage", 1.0))
PAIRS = tuple(("R", b) for b in ("REF", "S", "C", "N", "T", "SN", "ST")) + (
    ("N", "SN"),
    ("T", "ST"),
)
BUYCOUNT = np.array([len(x.path) for x in MENU])
ORDER = ("REF", *TASKS)


def summaries(law, panels, utilities, policy):
    n = len(law.b)
    actor, index, counts = np.unique(law.actor, return_inverse=True, return_counts=True)
    w = sample_weights(law.actor)
    exposure = np.zeros((n, 4))
    modal = np.zeros((2, 4))
    weakest = np.zeros(2)
    credit = purchases = 0.0
    model = {k: 0.0 for k in ARMS}
    for asset, weight in policy.items():
        b = asset.root
        arm = asset.arm
        rows = np.flatnonzero(law.b == b)
        action, bits = route(asset.tree)
        a = action[law.z[rows]]
        r = weight / UNIT
        g = panels[arm]
        u = utilities[arm]
        exposure[rows] += r * np.column_stack(
            (np.ones(len(rows)), u[rows, a], u[rows, 0], bits[law.z[rows]])
        )
        mass = r * w[rows]
        model[arm] += float(mass.sum())
        credit += float(mass @ BILL[a])
        purchases += float(mass @ BUYCOUNT[a])
        if len(rows):
            for j, quality in enumerate((actual(g[rows], a), g[rows, 0])):
                modal[j] += mass @ quality
                weakest[j] += mass @ quality.min(axis=1)
    np.testing.assert_array_equal(exposure[:, 0], np.ones(n))
    if abs(sum(model.values()) - 1) > 1e-12:
        raise ArithmeticError("exposure")
    cell = index * 16 + law.b * 4 + law.z
    parts = tuple(
        np.bincount(cell, weights=x / counts[index], minlength=16 * len(actor)).reshape(
            len(actor), 16
        )
        for x in exposure.T
    )
    bill = float(w @ exposure[:, 3])
    coef = np.asarray(list(map(float, outage.exact(parts))))
    summary = {}
    for label, p in SCENARIOS:
        summary[label] = {
            "J": float(np.polynomial.polynomial.polyval(p, coef)),
            "quality": ((1 - p) * modal[0] + p * modal[1]).tolist(),
            "weakest": float((1 - p) * weakest[0] + p * weakest[1]),
            "credits": (1 - p) * credit,
            "purchases": (1 - p) * purchases,
            "bits": (1 - p) * bill,
        }
    return parts, coef, summary, model


def bernstein(depth=4):
    basis = np.array(
        [
            [math.comb(i, j) / math.comb(4, j) if j <= i else 0 for j in range(5)]
            for i in range(5)
        ]
    )
    all_segments = [basis]
    for _ in range(depth):
        children = []
        for block in all_segments:
            left = [block[0]]
            right = [block[-1]]
            while len(block) > 1:
                block = (block[:-1] + block[1:]) / 2
                left.append(block[0])
                right.append(block[-1])
            children.extend([np.stack(left), np.stack(right[::-1])])
        all_segments = children
    return np.vstack([s[:4] for s in all_segments] + [all_segments[-1][-1:]])


def simultaneous(d, units):
    # On each interval the curve stays inside the hull of its local Bernstein coefficients.
    change = d[1 + units :] - d[0]
    matrix = bernstein().T
    width = np.concatenate(
        [np.abs(part @ matrix).max(axis=1) for part in np.array_split(change, 8)]
    )
    radius = float(np.quantile(width, 0.95, method="higher"))
    minimum, p = worst(d[0])
    return {
        "lowest": minimum,
        "p": p,
        "radius95": radius,
        "lower95": minimum - radius,
        "coefficients": d[0].tolist(),
    }


def contrast(d, units):
    result = {"continuous": simultaneous(d, units)}
    for label, p in SCENARIOS:
        v = np.polynomial.polynomial.polyval(p, d.T)
        result[label] = {
            "J": float(v[0]),
            "interval": np.quantile(v[units + 1 :], [0.025, 0.975]).tolist(),
            "leave_one": [float(v[1 : units + 1].min()), float(v[1 : units + 1].max())],
        }
    return result


def analyze(
    study,
    dest,
    folder,
    stage,
    original,
    extra,
    index,
    cut,
    used,
    main,
    lock,
    primary,
    new,
):
    raw, info = load(study, stage, index)
    if (
        canonical(info) != canonical(main["integrity"][stage])
        or set(raw["actor"]) & used
    ):
        raise ValueError("evaluation split")
    used.update(raw["actor"])
    law = history(raw, cut)
    del raw
    n = len(np.unique(law.actor))
    w = ev.draws(n)
    base = json.loads(original.read_bytes())
    if (
        base["lock"] != sha(primary)
        or extra["lock"] != sha(new)
        or extra["source"] != sha(original)
        or base["stage"] != stage
        or extra["stage"] != stage
    ):
        raise ValueError("unbound grades")
    checks = base["grade_digests"].copy()
    for k, v in extra["grade_digests"].items():
        if checks.setdefault(k, v) != v:
            raise ValueError("duplicated grades changed")
    means = {}
    details = {}
    comparisons = {}
    for kind in fh.KINDS:
        values = {task: [] for task in ORDER}
        for seed in SEEDS:
            model = f"{kind}-{seed}"
            panels = {
                arm: fh.panel(dest, folder, stage, model + "-" + arm, checks)
                for arm in ARMS
            }
            utilities = {k: utility(v) for k, v in panels.items()}
            plans = lock["models"][model]["plans"]
            for task in ORDER:
                strategy = (
                    reference()
                    if task == "REF"
                    else decode(plans[task]["lottery"], task)
                )
                parts, coef, summary, model_weights = summaries(
                    law, panels, utilities, strategy
                )
                a = np.concatenate(
                    [outage.curve(parts, block) for block in np.array_split(w, 8)]
                )
                np.testing.assert_allclose(a[0], coef, rtol=0, atol=2e-14)
                values[task].append(a)
                details[model + "-" + task] = {
                    "curve": coef.tolist(),
                    "arm": model_weights,
                    "scores": summary,
                }
            print(stage, model, flush=True)
        avg = {k: np.mean(block, axis=0) for k, block in values.items()}
        for task in ORDER:
            rows = [details[f"{kind}-{s}-{task}"] for s in SEEDS]
            item = {
                label: {
                    k: np.mean([r["scores"][label][k] for r in rows], axis=0).tolist()
                    for k in rows[0]["scores"][label]
                }
                for label, p in SCENARIOS
            }
            item["arm"] = {k: float(np.mean([r["arm"][k] for r in rows])) for k in ARMS}
            means[kind + "-" + task] = item
        for a, b in PAIRS:
            comparisons[kind + "-" + a + "-" + b] = contrast(avg[a] - avg[b], n)
    return {
        "people": n,
        "rows": len(law.actor),
        "replicates": ev.DRAWS,
        "seed": ev.DRAW_SEED,
        "main_grades": sha(original),
        "details": details,
        "means": means,
        "contrasts": comparisons,
    }


def run(repo, study, dest, primary, folder, new, policies, extra, validation, final):
    lock = json.loads(policies.read_bytes())
    law, checks, (index, _, cut, used, main) = fh.bind(
        study, repo, dest, primary, folder, new
    )
    fh.verify(dest, folder, checks, law, lock, primary, new)
    results = {"deployment": sha(policies), "other_grades": sha(extra)}
    for stage, source in (("validation", validation), ("final", final)):
        scores = json.loads(extra.read_bytes())[stage]
        results[stage] = analyze(
            study,
            dest,
            folder,
            stage,
            source,
            scores,
            index,
            cut,
            used,
            main,
            lock,
            primary,
            new,
        )
    if fh.code() != lock["code"] or json.loads(policies.read_bytes()) != lock:
        raise ValueError("protocol changed")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for k in (
        "repo",
        "study",
        "dest",
        "primary",
        "folder",
        "new",
        "policies",
        "extra",
        "validation",
        "final",
        "out",
    ):
        parser.add_argument(k, type=Path)
    args = vars(parser.parse_args())
    torch.set_num_threads(1)
    os.umask(0o077)
    fh.compact(args.pop("out"), run(**args))
