"""Evaluate informed controllers on the unchanged 4x4 risk partition."""

import argparse
import json
import os
from pathlib import Path

import assessment as ev
import numpy as np
import torch
from blend_rule import SEEDS, sample_weights
from freeze_nine import canonical, verify
from outcome import actual, utility
from policy_tree import MENU, lookup, recover
from recursive_value import history
from screen import load
from select_rule import sha
from train_nine import key

import freeze_public as fp
import product as pr

TESTS = {
    "all": ("loud-flex-deploy", "old-flex"),
    "count": ("count-flex-deploy", "old-flex"),
    "audio": ("loud-flex-deploy", "count-flex-deploy"),
    "feedback": ("loud-flex-deploy", "loud-commit-deploy"),
    "joint": ("loud-flex-deploy", "loud-flex-independent"),
}


def dispatch(law, groups, plans, refined):
    fallback = {k: ev.plan_for(plans, k) for k in fp.MODES}
    n = len(law.b)

    def collect(mode, g=None, method=None):
        out = np.full((2, n), -1, dtype=int)
        ids = groups[g] if g else np.zeros(n, dtype=int)
        for b in range(4):
            for extra in np.unique(ids[law.b == b]):
                chosen = fallback[mode][b]
                if g:
                    bank = refined[g + "-" + mode]["roots"][b][method + "_plan"]
                    if str(extra) in bank:
                        chosen = recover(bank[str(extra)])
                sel = (law.b == b) & (ids == extra)
                out[:, sel] = lookup(chosen)[:, law.z[sel]]
        if out.min() < 0:
            raise ArithmeticError("missing history")
        return out

    result = {"old-flex": collect("flex")}
    for mode, g, method in (
        ("flex", "count", "deploy"),
        ("flex", "loud", "deploy"),
        ("commit", "loud", "deploy"),
        ("flex", "loud", "independent"),
    ):
        result[f"{g}-{mode}-{method}"] = collect(mode, g, method)
    return result


def aggregate(law, grades, w, choices):
    stats, series = {}, {}
    u = utility(grades)
    p = sample_weights(law.actor)
    ids, group, n = np.unique(law.actor, return_inverse=True, return_counts=True)
    cells = group * 16 + law.b * 4 + law.z
    for method, (j, bits) in choices.items():
        v = u[np.arange(len(j)), j]
        scores = actual(grades, j)
        parts = [
            np.bincount(cells, weights=a / n[group], minlength=len(ids) * 16).reshape(
                len(ids), 16
            )
            for a in (np.ones(len(j)), v, bits)
        ]
        estimates = np.concatenate(
            [ev.nonlinear(parts, y) for y in np.array_split(w, 8)]
        )
        series[method] = estimates
        stats[method] = {
            "J": float(estimates[0]),
            "ce": float(-np.log1p(-4 * (p @ v)) / 4),
            "quality": (p @ scores).tolist(),
            "weakest": float(p @ scores.min(1)),
            "mean_purchases": float(p @ np.array([len(MENU[k].path) for k in j])),
            "mean_credits": float(p @ np.array([MENU[k].cost for k in j])),
            "mean_bits": float(p @ bits),
            "first": np.bincount(
                [MENU[k].path[0] if MENU[k].path else 0 for k in j], minlength=3
            ).tolist(),
        }
    return stats, series


def summary(details, vectors, n):
    means = {}
    tests = {}
    for kind, arm in fp.FAMILIES:
        label = kind + "-" + arm
        ids = [key(kind, s, arm) for s in SEEDS]
        block = {}
        avg = {}
        for method in details[ids[0]]:
            current = [details[name][method] for name in ids]
            block[method] = {
                k: np.mean([r[k] for r in current], axis=0).tolist()
                for k in current[0]
                if k != "first"
            }
            avg[method] = np.mean([vectors[name][method] for name in ids], axis=0)
        means[label] = block
        tests[label] = {}
        for name, (positive, negative) in TESTS.items():
            d = avg[positive] - avg[negative]
            tests[label][name] = {
                "gain": float(d[0]),
                "interval": np.quantile(d[n + 1 :], [0.025, 0.975]).tolist(),
                "jackknife": [float(d[1 : n + 1].min()), float(d[1 : n + 1].max())],
            }
    return means, tests


def evaluate(repo, study, dest, primary, cohort, outcomes):
    first = json.loads(primary.read_bytes())
    study_lock = json.loads(cohort.read_bytes())
    previous = json.loads(outcomes.read_bytes())
    stage = previous["stage"]
    if (
        stage not in ("validation", "final")
        or sha(primary) != previous["lock"]
        or study_lock["primary"] != sha(primary)
        or study_lock["code"] != fp.code()
    ):
        raise ValueError("different study")
    index, _, cut, known = verify(study, repo, dest, first)
    raw, meta = load(study, stage, index)
    if known & set(raw["actor"]) or canonical(meta) != canonical(
        first["integrity"][stage]
    ):
        raise ValueError("different holdout")
    law = history(raw, cut)
    groups = pr.observed(raw, study_lock["energy_threshold"])
    n = len(np.unique(law.actor))
    w = ev.draws(n)
    details, vectors = {}, {}
    for name in fp.models():
        grades = fp.panel(dest, stage, name, previous["grade_digests"][name])
        choices = dispatch(
            law, groups, first["rules"][name]["plans"], study_lock["fit"][name]
        )
        details[name], vectors[name] = aggregate(law, grades, w, choices)
        base = previous["details"][name]["flex"]
        for k, v in details[name]["old-flex"].items():
            np.testing.assert_allclose(v, base[k], rtol=0, atol=2e-14)
    means, tests = summary(details, vectors, n)
    return {
        "stage": stage,
        "main_scores": sha(outcomes),
        "cohort": sha(cohort),
        "people": n,
        "draws": ev.DRAWS,
        "details": details,
        "averages": means,
        "contrasts": tests,
        "pairs": TESTS,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "study", "dest", "primary", "cohort", "outcomes", "out"):
        p.add_argument(k, type=Path)
    a = vars(p.parse_args())
    torch.set_num_threads(1)
    os.umask(0o077)
    dest = a.pop("out")
    fp.write(dest, evaluate(**a))
