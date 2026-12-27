"""Couple two replacements of transient development data at fixed search cost."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import improver as imp
import shift


def checksum(array):
    return sha256(array.astype("<i8", copy=False).tobytes(order="C")).hexdigest()


def coupled(rng):
    x, y = shift.generation(rng)
    second, third = x.copy(), y.copy()
    rows = slice(96, 144)
    second[rows, :4] -= 2 * y[rows, None]
    second[rows, 4:] += 2 * y[rows, None]
    third[rows] *= -1
    signs = np.asarray([1]*4 + [-1]*4)[None, :]
    noise = x[rows] - y[rows, None] * signs
    if not (np.array_equal(noise, second[rows] + y[rows, None] * signs)
            and np.array_equal(noise, x[rows] + third[rows, None] * signs)
            and np.abs(noise).max() <= imp.L//2):
        raise ValueError("counterfactual noise")
    return {"A": (x, y), "B": (second, y), "C": (x, third)}


def trial(step, seed):
    rng = np.random.default_rng(seed)
    one, two = coupled(rng), coupled(rng)
    record = {"seed": seed, "arms": {}, "test": {}}
    programs = {}
    for name, first in one.items():
        combined = tuple(np.concatenate(pair) for pair in zip(first, two[name], strict=True))
        log = []
        programs[name] = imp.recursive(step, (first, combined), 0, imp.START, log)
        record["arms"][name] = {"path": log, "development": list(map(checksum, combined)),
                                 "risks": {}}
    for index, family in enumerate(imp.FAMILIES):
        x, y = imp.data(rng, 256, index)
        record["test"][family] = [checksum(x), checksum(y)]
        statistics = imp.summaries(x)
        for name, program in programs.items():
            yhat = imp.predict(step, statistics, np.zeros_like(y), program)
            risk = float(((yhat-y)**2).sum())/(len(y)*imp.L**2)
            record["arms"][name]["risks"][family] = risk
    return record


def contrast(gap):
    paired = gap.mean(axis=1)
    avg = float(paired.mean())
    half = float(imp.CRITICAL * paired.std(ddof=1) / len(paired)**.5)
    return {"mean": avg, "t95": [avg-half, avg+half],
            "positive": int((paired > 0).sum()), "zero": int((paired == 0).sum()),
            "negative": int((paired < 0).sum()),
            "by_family": dict(zip(imp.FAMILIES, gap.mean(axis=0).tolist(), strict=True))}


def study(path):
    raw = imp.load(path)
    count = 0

    def step(*args):
        nonlocal count
        count += 1
        return raw(*args)

    records = [trial(step, s) for s in range(993001, 993033)]
    metrics, choices = {}, {}
    for name in "ABC":
        arms = [r["arms"][name] for r in records]
        metrics[name] = np.asarray([[a["risks"][f] for f in imp.FAMILIES] for a in arms])
        choices[name] = dict(Counter(str(a["path"][1]["produced"]["estimator"]) for a in arms))
    primary = contrast(metrics["B"]-metrics["A"])
    sensitivity = contrast(metrics["C"]-metrics["A"])
    if count != len(records)*3*(9*(192+384)+4*256):
        raise ValueError("operation count")
    return {"primary_B_minus_A": primary, "sensitivity_C_minus_A": sensitivity,
            "means": {k: float(v.mean()) for k, v in metrics.items()},
            "summary_index_counts": choices, "supports_inclusion": primary["t95"][0] > 0,
            "native_calls": count, "calls_per_arm_per_seed": {"training": 5184, "test": 1024},
            "library": sha256(path.read_bytes()).hexdigest(), "records": records}


if __name__ == "__main__":
    print(json.dumps(study(Path(sys.argv[1])), sort_keys=True, separators=(",", ":"), allow_nan=False))
