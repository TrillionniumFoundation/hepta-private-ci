"""Evaluate original dispatched portfolios over all paid drop and signal paths."""

import argparse
import hashlib
import json
from pathlib import Path

import assessment as ae
import compare_memory as common
import numpy as np
import recursive_value as rv
from blend_rule import sample_weights
from train_coverage import frozen_context

import empirical as emp
import material_dynamic as md
import optimum
import reservation as pr
import reserve_policy as rp

FIELDS = (
    "net",
    "bits",
    "at_128",
    "sent",
    "reserved",
    "credits",
    "attempts",
    "received",
    "failed",
    "text",
    "image",
    "sound",
    "video",
    "weakest",
    "late",
    "early",
    "revisions",
)
TESTS = {k: ("joint", k) for k in pr.ARMS if k != "joint"}
HERE = Path(__file__).resolve().parent


def inputs(index, root, rav, stage, folder, cut):
    file = HERE / f"materials_{stage}_v1.json"
    info = json.loads(file.read_text())
    if info["versions"] != md.version() or info["stage"] != stage:
        raise ValueError("changed content")
    raw, meta = md.roster(index, root, rav, stage)
    if json.loads(json.dumps(meta)) != info["meta"]:
        raise ValueError("wrong roster")
    law = rv.history(raw, cut)
    if (
        hashlib.sha256(
            law.b.tobytes() + law.z.tobytes() + law.actor.tobytes()
        ).hexdigest()
        != info["law"]
    ):
        raise ValueError("different evaluation cells")
    return (
        law,
        {
            name: md.saved(folder, stage, name, item)
            for name, item in info["models"].items()
        },
        emp.digest(file),
    )


def outcome(q, plan, event, denom):
    mode, _ = plan
    action = pr.MENU[event.j]
    quality = q[:, action.source, np.arange(4)]
    weakest = quality.min(1)
    r = quality.sum(1) / 8 + weakest / 2
    credits = action.cost + 2 * event.failed
    if credits > 8 or event.sent > pr.valid("joint", plan):
        raise ValueError("actual expenditure exceeds reservation")
    u = -np.expm1(-4 * (r - credits / denom)) / 4
    original = -np.expm1(-4 * (r - credits / 128)) / 4
    got = len(action.path)
    failures = int(event.failed > 0)
    z = np.empty((len(q), len(FIELDS)))
    z[:, 0] = u
    z[:, 1] = event.bits
    z[:, 2] = original
    z[:, 3:9] = [
        event.sent,
        pr.valid("joint", plan),
        credits,
        got + failures,
        got,
        failures,
    ]
    z[:, 9:13] = quality
    z[:, 13] = weakest
    z[:, 14:] = [
        mode == "L" and 2 in action.path,
        mode == "E",
        sum(i != 0 for i in action.source),
    ]
    return z


def dispatch(law, bank, name, arm, denom, policies, hazard=1):
    val = np.zeros((len(law.b), len(FIELDS)))
    weight = np.zeros(len(val))
    for b, pi in enumerate(policies):
        optimum.check(arm, pi)
        for z in pr.STATES:
            rows = np.flatnonzero((law.b == b) & (law.z == z))
            if not len(rows):
                continue
            for plan, num in pi:
                q = bank[name + plan[0] + pr.family(arm)][rows]
                for event in pr.trace(plan, z, hazard):
                    mass = (num * event.prob) / (optimum.TICK * pr.DEN)
                    val[rows] += mass * outcome(q, plan, event, denom)
                    weight[rows] += mass
    if not (
        np.all(weight == 1)
        and np.isfinite(val).all()
        and val[:, 4].max() <= 51
        and val[:, 3].max() <= 51
        and (val[:, 3] <= val[:, 4] + 1e-13).all()
    ):
        raise ArithmeticError("ledger")
    return val


def summary(law, values, draw):
    groups, i, c = np.unique(law.actor, return_inverse=True, return_counts=True)
    index = i * 16 + 4 * law.b + law.z

    def totals(v):
        return np.bincount(index, weights=v / c[i], minlength=len(groups) * 16).reshape(
            len(groups), 16
        )

    mass = totals(np.ones(len(i)))
    bits = totals(values[:, 1])
    parts = (mass, totals(values[:, 0]), bits)
    series = np.concatenate([ae.nonlinear(parts, w) for w in np.array_split(draw, 8)])
    original = ae.nonlinear((mass, totals(values[:, 2]), bits), draw[:1])[0]
    means = sample_weights(law.actor) @ values
    report = {
        k: float(v)
        for k, v in zip(FIELDS, means, strict=True)
        if k not in ("net", "at_128")
    }
    report.update(J=float(series[0]), J_original=float(original))
    if report["J_original"] > report["J"] + 1e-13:
        raise ArithmeticError("fee order")
    return series, report


def summarize(law, bank, policies, denominator, draw):
    metrics = {}
    data = {}
    for seed in emp.SEEDS:
        for arm in pr.ARMS:
            tag = str(seed) + arm
            tables = [
                optimum.decode(
                    arm, policies[f"{seed}-{denominator}-{b}-{arm}"]["policy"]
                )
                for b in range(4)
            ]
            values = dispatch(law, bank, str(seed), arm, denominator, tables)
            data[tag], metrics[tag] = summary(law, values, draw)
    return {
        "individual": metrics,
        "average": common.mean(metrics, pr.ARMS),
        "comparisons": common.compare(data, len(np.unique(law.actor)), TESTS, 42),
    }


def run(repo, root, rav, folder, stage):
    locked = rp.verify_lock(True)["records"]
    index, parent, *_ = frozen_context(repo, root)
    law, bank, stamp = inputs(index, root, rav, stage, folder, parent["cut"])
    n = len(np.unique(law.actor))
    draw = ae.draws(n)
    result = {}
    for d in pr.PRICES:
        result[str(d)] = summarize(law, bank, locked, d, draw)
        print(stage, d, result[str(d)]["average"]["joint"]["J"], flush=True)
    return {
        "actors": n,
        "requests": len(law.b),
        "stage": stage,
        "lock": emp.digest(rp.LOCK),
        "materials": stamp,
        "implementation": emp.digest(Path(__file__)),
        "rates": result,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("repo", "root", "rav", "folder"):
        parser.add_argument(name, type=Path)
    parser.add_argument("stage", choices=("ieo", "rav"))
    args = parser.parse_args()
    results = run(args.repo, args.root, args.rav, args.folder, args.stage)
    with (HERE / f"scored_{args.stage}_v1.json").open("x") as f:
        print(
            json.dumps(results, allow_nan=False, sort_keys=True, separators=(",", ":")),
            file=f,
        )
