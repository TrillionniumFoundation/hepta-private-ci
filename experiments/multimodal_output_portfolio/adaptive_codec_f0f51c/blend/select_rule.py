"""Actor-weighted validation selection for matched root and feedback allocations."""

import argparse
import hashlib
import json
import os
from pathlib import Path

import numpy as np

from blend_rule import (
    ACTIONS,
    RIDGE,
    SEEDS,
    SPECS,
    execute,
    pack,
    rewards,
    sample_weights,
    static,
    train,
)
from curves import MENU

CORPORA = ("crema", "rav")
BASE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def program():
    return {
        k: sha(BASE / k)
        for k in (
            "PLAN_ZH.md",
            "blend_rule.py",
            "curves.py",
            "panels.py",
            "select_rule.py",
            "evaluate_rule.py",
        )
    }


def save(path, data):
    with path.open("x") as f:
        print(json.dumps(data, sort_keys=True, allow_nan=False, indent=2), file=f)


def law_sha(rule):
    h = hashlib.sha256(repr((rule.mode, rule.inputs, rule.menu)).encode())
    for a in (rule.center, rule.sd, rule.weights, rule.bias):
        h.update(str(a.shape).encode())
        h.update(a.astype("<f8").tobytes())
    return h.hexdigest()


def datasets(folder, name, stage):
    parts = [pack(folder, name, stage, s) for s in SEEDS]
    for sample in parts[1:]:
        np.testing.assert_array_equal(parts[0]["actor"], sample["actor"])
    return parts


def disjoint(*parts):
    seen = set()
    for pieces in parts:
        ids = set(pieces[0]["actor"])
        if ids & seen:
            raise ValueError("overlapping people")
        seen.update(ids)


def fit_spec(tr, val, spec):
    rows = []
    for ridge in RIDGE:
        scores = []
        ids = []
        for base, check in zip(tr, val, strict=True):
            rule = train(base, spec, ridge)
            ids.append(law_sha(rule))
            actions = execute(rule, check)
            scores.append(
                float(sample_weights(check["actor"]) @ rewards(check, actions))
            )
        rows.append(
            {"penalty": ridge, "ce": float(-np.log(np.mean(scores)) / 4), "models": ids}
        )
    return {"rows": rows, "index": int(np.argmax([r["ce"] for r in rows]))}


def choose(folder, name):
    tr, val = [datasets(folder, name, p) for p in ("train", "validation")]
    disjoint(tr, val)
    values = np.mean([sample_weights(v["actor"]) @ static(v) for v in val], axis=0)
    best = {
        k: int(indices[np.argmin(values[indices])]) for k, indices in ACTIONS.items()
    }
    return {
        "panels": {
            p.name: sha(p)
            for s in ("train", "validation")
            for p in sorted(folder.glob(f"{name}-{s}-*.npz"))
        },
        "static": best,
        "all_static_ce": (-np.log(values) / 4).tolist(),
        "decisions": {"_".join(spec): fit_spec(tr, val, spec) for spec in SPECS},
    }


def freeze(folder):
    result = {"code": program(), "menu": list(MENU)}
    for name in CORPORA:
        result[name] = choose(folder, name)
        print(
            name,
            result[name]["static"],
            [MENU[v] for v in result[name]["static"].values()],
        )
    return result


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("folder", type=Path)
    a.add_argument("output", type=Path)
    args = a.parse_args()
    os.umask(0o077)
    save(args.output, freeze(args.folder))
