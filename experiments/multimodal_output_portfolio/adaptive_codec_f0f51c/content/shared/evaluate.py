"""Lock the static portfolio on validation then evaluate full sequences on diagnostic cases."""

import argparse
import json
import math
from pathlib import Path

import numpy as np

from backward import learn
from portfolio import (
    ARMS,
    BUDGETS,
    CHANGED,
    COST,
    FEE,
    IV,
    MASK,
    MENU,
    SEEDS,
    SOURCE,
    I,
    V,
    at,
    columns,
    read,
    summarize_interactions,
)


def load_split(folder, stage, arm, ref):
    return [read(folder, stage, arm + "-" + str(s), ref) for s in SEEDS]


def joined(rows):
    groups = np.concatenate([x.group for x, m, q in rows])
    m = np.concatenate([m for x, m, q in rows])
    q = np.concatenate([q for x, m, q in rows])
    return groups, m, q


def static(m, b):
    means = m.mean(0)
    legal = columns(b)
    one = legal[(CHANGED[legal] <= 1) & (MASK[legal] != 3)]
    return {
        key: int(idx[means[idx].argmin()])
        for key, idx in (("fixed", legal), ("old_fixed", one))
    }


def ce(m):
    return -math.log(float(m.mean())) / 4


def paired(src, ref, groups):
    diff = []
    for actor in np.unique(groups):
        rows = groups == actor
        diff.append(ce(src[rows]) - ce(ref[rows]))
    return {
        "gain": ce(src) - ce(ref),
        "wins_ties_losses": [
            sum(d > 0 for d in diff),
            sum(d == 0 for d in diff),
            sum(d < 0 for d in diff),
        ],
        "gain_range": [min(diff), max(diff)],
    }


def decisions(rows, laws, b, fixed):
    groups, m, _ = joined(rows)
    result = {k: np.full(len(groups), j, dtype=int) for k, j in fixed.items()}
    result["initial"] = np.zeros(len(groups), dtype=int)
    if b >= 6:
        for label, idx in (("iv", IV), ("still", I), ("video", V)):
            result[label] = np.full(len(groups), idx, dtype=int)
    result["commit"] = np.concatenate(
        [
            law.plan(x.x[:, 0], b, False)
            for law, (x, _, _) in zip(laws, rows, strict=True)
        ]
    )
    dynamic = [law.execute(x.x, b) for law, (x, _, _) in zip(laws, rows, strict=True)]
    result["feedback"] = np.concatenate([d[0] for d in dynamic])
    first = np.concatenate([d[1] for d in dynamic])
    idx = columns(b)
    result["oracle"] = idx[m[:, idx].argmin(1)]
    return result, first


def summary(rows, laws, b, fixed):
    groups, m, _ = joined(rows)
    routes, first = decisions(rows, laws, b, fixed)
    out = {}
    values = {k: at(m, r) for k, r in routes.items()}
    for k, j in routes.items():
        if not np.isin(j, columns(b)).all():
            raise ValueError("budget")
        z = values[k]
        if np.any(z < values["oracle"]):
            raise ValueError("oracle consistency")
        out[k] = {
            "ce": ce(z),
            "fee_mean": float(FEE[j].mean()),
            "max_debit": int(COST[j].max()),
            "masks": np.bincount(MASK[j], minlength=4).tolist(),
            "edits": np.bincount(CHANGED[j], minlength=5).tolist(),
            "revised_heads": (SOURCE[j] > 0).sum(0).tolist(),
            "distinct_packages": len(np.unique(j)),
            "vs_initial": paired(z, values["initial"], groups),
            "vs_fixed": paired(z, values["fixed"], groups),
        }
    out["feedback"]["vs_commit"] = paired(values["feedback"], values["commit"], groups)
    out["feedback"]["mismatch_fixed"] = int(
        (routes["feedback"] != routes["fixed"]).sum()
    )
    out["feedback"]["first_grants"] = np.bincount(first, minlength=3).tolist()
    return out


def evaluate(folder, seal):
    ref = json.loads(
        Path(__file__).resolve().parents[1].joinpath("score_v1.json").read_bytes()
    )
    laws = {}
    locked = {}
    for arm in ARMS:
        tr = load_split(folder, "train", arm, ref)
        laws[arm] = [learn(x) for x, m, q in tr]
        val = load_split(folder, "validation", arm, ref)
        m = joined(val)[1]
        locked[arm] = {str(b): static(m, b) for b in BUDGETS}
        print(arm, locked[arm], flush=True)
    with seal.open("x") as f:
        print(json.dumps(locked, indent=2), file=f)
    report = {
        "lock": locked,
        "codebook": {str(j): [a.cost, a.mask, *a.source] for j, a in enumerate(MENU)},
    }
    for stage in ("validation", "diagnostic"):
        scores = {}
        for arm in ARMS:
            bundle = load_split(folder, stage, arm, ref)
            _, m, q = joined(bundle)
            scores[arm] = {"rows": len(m), "complement": summarize_interactions(q)}
            for b in BUDGETS:
                r = summary(bundle, laws[arm], b, locked[arm][str(b)])
                scores[arm][str(b)] = r
                print(
                    stage,
                    arm,
                    b,
                    *[
                        round(r[k]["ce"], 8)
                        for k in (
                            "initial",
                            "old_fixed",
                            "fixed",
                            "commit",
                            "feedback",
                            "oracle",
                        )
                    ],
                    flush=True,
                )
        report[stage] = scores
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("seal", type=Path)
    ap.add_argument("output", type=Path)
    a = ap.parse_args()
    report = evaluate(a.folder, a.seal)
    with a.output.open("x") as f:
        print(json.dumps(report, indent=2, allow_nan=False), file=f)
