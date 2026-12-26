"""Why can more correct text on a fixed budget reduce recursive utility?"""

import argparse
import json
import os
from pathlib import Path

import assessment as ev
import numpy as np
import torch
from blend_rule import SEEDS
from freeze_nine import canonical, digest, verify
from outcome import actual, utility
from policy_tree import MENU
from recursive_value import TAU, history
from screen import load
from select_rule import sha

import freeze_hedge as fh
from market_joint import BUY, STOP, UNIT, decode

METRICS = (
    "purchase",
    "text",
    "weakest",
    "raw_quality",
    "raw_payment",
    "raw_net",
    "corrections",
    "spoiled",
    "content",
    "charge",
    "net_terminal",
    "state_risk",
    "root_risk",
    "J",
)
C = MENU[5].cost / 128


def U(x):
    return -np.expm1(-4 * x) / 4


def pieces(law, grades, sn):
    if len(sn) != 4 or any(
        a.tree not in (STOP, BUY) or a.arm != "S" or w != UNIT for a, w in sn.items()
    ):
        raise ValueError("not a pure supervision allocation")
    action = np.array(
        [int(next(a.tree == BUY for a in sn if a.root == b)) for b in range(4)]
    )
    d = action[law.b] - 0.5
    g, h = (actual(grades, np.full(len(d), a)) for a in (0, 5))
    if not (
        np.array_equal(g[:, 1:], h[:, 1:])
        and np.isin(g[:, 0], [0, 1]).all()
        and np.isin(h[:, 0], [0, 1]).all()
    ):
        raise ValueError("unsupported revisions")

    def raw(a):
        return a.sum(1) / 8 + a.min(1) / 2

    x = raw(g)
    y = raw(h)
    u = U(x)
    v = U(y - C)
    reward = U(y) - u
    paid = -np.expm1(4 * C) * np.exp(-4 * y) / 4
    np.testing.assert_allclose(v - u, reward + paid, rtol=0, atol=2e-15)
    np.testing.assert_allclose(
        utility(grades)[:, [0, 5]], np.column_stack((u, v)), rtol=0, atol=2e-15
    )
    text = h[:, 0] - g[:, 0]
    gap = h.min(1) - g.min(1)
    term = d[:, None] * np.column_stack(
        (
            np.ones(len(d)),
            text,
            gap,
            y - x,
            np.full(len(d), -C),
            y - x - C,
            reward * (text > 0),
            reward * (text < 0),
            reward,
            paid,
            v - u,
        )
    )
    ids, idx, n = np.unique(law.actor, return_inverse=True, return_counts=True)
    moments = np.zeros((len(ids), term.shape[1]))
    np.add.at(moments, idx, term / n[idx, None])
    grid = 16 * idx + 4 * law.b + law.z
    cells = [
        np.bincount(grid, weights=row / n[idx], minlength=16 * len(ids)).reshape(
            len(ids), 16
        )
        for row in (np.ones(len(d)), 0.5 * (u + v), u + action[law.b] * (v - u))
    ]
    return moments, cells


def compute(parts, w, tau):
    moments, cells = parts
    vals = w @ moments
    tables = []
    for item in cells:
        t = (w @ item).reshape(len(w), 4, 4)
        tables.append((t + tau * t.mean(axis=2, keepdims=True)) / (1 + tau))
    m, ref, sn = tables

    def risk(t):
        penalty = np.divide(t * t, m, out=np.zeros_like(m), where=m > 0)
        root = (t - penalty).sum(2)
        prob = m.sum(2)
        outer = np.divide(root * root, prob, out=np.zeros_like(prob), where=prob > 0)
        return np.column_stack(
            (-penalty.sum((1, 2)), -outer.sum(1), (root - outer).sum(1))
        )

    diff = risk(sn) - risk(ref)
    allvalues = np.column_stack((vals, diff))
    np.testing.assert_allclose(vals[:, 6] + vals[:, 7], vals[:, 8], rtol=0, atol=1e-14)
    np.testing.assert_allclose(
        vals[:, 3], vals[:, 1] / 8 + vals[:, 2] / 2, rtol=0, atol=1e-14
    )
    np.testing.assert_allclose(
        vals[:, 8] + vals[:, 9] + diff[:, :2].sum(1), diff[:, 2], rtol=0, atol=1e-14
    )
    return allvalues


def assess(stage, law, dest, primary, score, lock, hedge, kind):
    n = len(np.unique(law.actor))
    w = ev.draws(n)
    outcomes = []
    for seed in SEEDS:
        model = f"{kind}-{seed}"
        label = model + "-S"
        result = lock["models"][model]["plans"]["SN"]
        p = decode(result["lottery"], "SN")
        path = (
            dest
            / (("training" if stage == "train" else stage) + "-grades")
            / (label + ".npy")
        )
        grades = np.load(path, allow_pickle=False)
        if stage == "train":
            check = primary["rules"][label]["grades"]
            goal = result["certificate"]["coefficients"][0]
        else:
            check = score["grade_digests"][label]
            details = hedge[stage]["details"]
            goal = (
                details[model + "-SN"]["curve"][0] - details[model + "-REF"]["curve"][0]
            )
        if digest(grades) != check:
            raise ValueError("grade changes")
        data = pieces(law, grades, p)
        full = np.concatenate(
            [
                compute(data, part, TAU if stage == "train" else 0.0)
                for part in np.array_split(w, 12)
            ]
        )
        if abs(full[0, -1] - goal) > 2e-14:
            raise ArithmeticError("recursive transfer")
        outcomes.append(full)
    out = np.mean(outcomes, axis=0)
    return {
        key: {
            "mean": float(out[0, i]),
            "paired": np.quantile(out[1 + n :, i], [0.025, 0.975]).tolist(),
        }
        for i, key in enumerate(METRICS)
    }


def run(repo, study, dest, primary, policies, assessment, validation, final):
    base = json.loads(primary.read_bytes())
    lock = json.loads(policies.read_bytes())
    report = json.loads(assessment.read_bytes())
    if (
        report["deployment"] != sha(policies)
        or lock["primary"] != sha(primary)
        or lock["code"] != fh.code()
    ):
        raise ValueError("wrong source")
    index, _, cut, _ = verify(study, repo, dest, base)
    result = {
        "code": sha(Path(__file__)),
        "assessment": sha(assessment),
        "policies": sha(policies),
        "replicates": ev.DRAWS,
    }
    for stage, source in (
        ("train", None),
        ("validation", validation),
        ("final", final),
    ):
        raw, meta = load(study, stage, index)
        if canonical(meta) != canonical(base["integrity"][stage]):
            raise ValueError("wrong data")
        if source and report[stage]["main_grades"] != sha(source):
            raise ValueError("wrong baseline")
        origin = json.loads(source.read_bytes()) if source else None
        law = history(raw, cut)
        del raw
        result[stage] = {}
        for kind in fh.KINDS:
            rows = assess(stage, law, dest, base, origin, lock, report, kind)
            result[stage][kind] = rows
            print(
                stage,
                kind,
                [round(1e6 * rows[k]["mean"], 3) for k in METRICS],
                flush=True,
            )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in (
        "repo",
        "study",
        "dest",
        "primary",
        "policies",
        "assessment",
        "validation",
        "final",
        "out",
    ):
        p.add_argument(k, type=Path)
    a = vars(p.parse_args())
    os.umask(0o077)
    torch.set_num_threads(1)
    fh.compact(a.pop("out"), run(**a))
