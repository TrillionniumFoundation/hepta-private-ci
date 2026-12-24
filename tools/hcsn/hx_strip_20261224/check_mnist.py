"""Verify temporal order of the stopping rule, scores and original GPU observations."""

from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import random
from statistics import mean, median, stdev

from mnist_trial import ARMS, DATA, SEEDS_LARGE
from mnist_package import build_mnist


def verify():
    r = json.loads(Path("mnist_t4.json").read_text())
    code = build_mnist().encode()
    raw = json.dumps(r, separators=(",", ":"), allow_nan=False).encode()
    assert (
        sha256(code).hexdigest()
        == "cc162c3139422b90b621518811e3b6915aae243583a40be33f5c8036b6a13e4e"
    )
    assert (
        sha256(raw).hexdigest()
        == "df96e074e0b9c54ffe694a02948113cec7754021fe8b5adab7739fd390f8ccbb"
    )
    assert (r["dataset"], r["device"], r["n"], r["v"], r["test"]) == (
        DATA,
        "Tesla T4",
        55000,
        5000,
        10000,
    )
    order = []
    for seed in SEEDS_LARGE:
        arms = ARMS.copy()
        random.Random(seed).shuffle(arms)
        order.extend((seed, m) for m in arms)
    assert [(x["seed"], x["mode"]) for x in r["results"]] == order
    for x in r["results"]:
        m = x["mode"]
        assert (
            x["device"] == "cuda"
            and 0 <= x["correct"] <= 10000
            and len(bytes.fromhex(x["pred"])) == 32
        )
        fast = m.endswith(("_linear", "_nys"))
        assert x["parameters"] == {"raw_nys": 0, "attention": 4756}.get(m, 4906)
        assert len(x["history"]) == (1 if fast else 12)
        assert x["query"] > 0 and x["peak"] > 0
        if fast:
            assert 0 <= x["residual"] < 1e-7
        start = 0
        reached = {}
        for i, (v, secs) in enumerate(x["history"], 1):
            assert 0 <= v <= 5000 and start < secs and isfinite(secs)
            for level in [95, 97]:
                if v >= 50 * level:
                    reached.setdefault(str(level), i)
            start = secs
        assert {level: pair[0] for level, pair in x["marks"].items()} == reached
        assert all(0 <= a[1] <= 10000 for a in x["marks"].values())
        assert all(a[0] != len(x["history"]) or a[1] == x["correct"] for a in x["marks"].values())
    return r


def summarize(r):
    print("initial overhead", r["optimizer"], r["fields"], r["compile"])
    for name in ARMS:
        rows = [v for v in r["results"] if v["mode"] == name]
        acc = [v["correct"] / 100 for v in rows]
        extra = (r["fields"] + r["compile"]) if name.startswith("fast") else 0.0
        print(
            name,
            [
                round(a, 5)
                for a in [
                    mean(acc),
                    stdev(acc),
                    median(v["history"][-1][1] for v in rows),
                    median(v["query"] for v in rows),
                    max(v["peak"] for v in rows) / 2**20,
                ]
            ],
            acc,
        )
        for level in ["95", "97"]:
            hit = [v for v in rows if level in v["marks"]]
            time = lambda v: v["history"][v["marks"].get(level, [0])[0] - 1][1]
            print(
                level,
                len(hit),
                median(map(time, hit)) if hit else None,
                mean(v["marks"][level][1] / 100 for v in hit) if hit else None,
                median(map(time, rows)),
                median(map(time, rows)) + extra,
            )


if __name__ == "__main__":
    summarize(verify())
