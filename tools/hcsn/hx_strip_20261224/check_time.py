"""Verify subject-level paired comparisons, preserving all windows and seeds."""

from hashlib import sha256
import json
from pathlib import Path
import random
from statistics import median

import numpy as np
from pyramid import TEMP_ARMS, SEEDS_TIME
from pyramid_package import build_temporal


def verify():
    r = json.loads(Path("temporal_t4.json").read_text())
    assert (
        sha256(build_temporal().encode()).hexdigest()
        == "f58b33779ba91ec2547548d25ef6e0a5413ab697be136b8fa8ef3ee31ab52249"
    )
    assert (
        sha256(json.dumps(r, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
        == "3026d71054e206a6aa710ba93df3243a68cc50e5cedc912db3ad4e8e8bdd12d2"
    )
    assert r["dataset"] == "2045e435c955214b38145fb5fa00776c72814f01b203fec405152dac7d5bfeb0"
    assert (r["device"], r["n"], r["val"], r["test"]) == ("Tesla T4", 6362, 990, 2947)
    assert len(set(r["subjects"])) == len(r["counts"]) == 9 and sum(r["counts"]) == 2947
    plan = []
    for seed in SEEDS_TIME:
        order = TEMP_ARMS.copy()
        random.Random(seed).shuffle(order)
        plan.extend((seed, m) for m in order)
    assert [(q["seed"], q["mode"]) for q in r["results"]] == plan
    for q in r["results"]:
        assert q["params"] == {"summary_kernel": 0, "diagonal": 2694, "attention": 2586}.get(
            q["mode"], 2646
        )
        assert q["correct"] == sum(q["by_subject"]) and 0 <= q["val"] <= 990
        assert all(0 <= a <= b for a, b in zip(q["by_subject"], r["counts"], strict=True))
        assert min(q["query"], q["train"]) > 0 and len(bytes.fromhex(q["pred"])) == 32
    return r


def summary(r):
    print(r["setup"], r["subjects"], r["counts"])
    sample = np.random.default_rng(4573).integers(9, size=(20000, 9))
    profiles = {}
    for m in TEMP_ARMS:
        items = [q for q in r["results"] if q["mode"] == m]
        a = np.array([q["by_subject"] for q in items]) / np.array(r["counts"]) * 100
        profiles[m] = a.mean(0)
        d = profiles["boundary"] - profiles[m]
        print(
            m,
            np.round(
                [
                    a.mean(),
                    a.mean(1).std(ddof=1),
                    np.mean([q["correct"] for q in items]) / 29.47,
                    np.mean([q["val"] for q in items]) / 9.9,
                    median(q["train"] for q in items),
                    1000 * median(q["query"] for q in items),
                    d.mean(),
                    *np.quantile(d[sample].mean(1), [0.025, 0.975]),
                    (d > 0).sum(),
                ],
                4,
            ).tolist(),
        )


if __name__ == "__main__":
    summary(verify())
