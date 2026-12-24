"""Evaluate the contract intervention, verify both controls, and recompute slope bounds."""

from hashlib import sha256
import json
from pathlib import Path
import random
from statistics import mean, median, stdev
import sys

import numpy as np
from scipy.special import expit, logit

from contract_bounds import proof
from contracts import RANGES, nominal, physical
from contract_test import run


def digest(raw):
    return sha256(raw).hexdigest()


def load(name):
    return json.loads(Path(name + ".json").read_text())


def verify(source=None):
    if source is None:
        from contract_package import build_chart

        src = build_chart().encode()
    else:
        src = Path(source).read_bytes()
    assert digest(src) == "b83dbe1265c2ad41a7f5ec05fe4458e45e331c0f48f2c366c55f2c52a4a48115"
    result = load("chart_t4")
    raw = json.dumps(result, separators=(",", ":"), allow_nan=False).encode()
    assert (
        len(raw) == 22391
        and digest(raw) == "5109e9249777e512ca9b79454cad3906e6048be1c37913ea6f2a62344b27bff0"
    )
    bounds = proof()
    archived = load("contract_bounds")
    assert len(bounds["regions"]) == 14 and bounds["floor"] > 45000
    if bounds["digest"] == archived["digest"]:
        assert bounds == archived
    else:
        print("Floating point bank differs, recomputed minimum", bounds["floor"])
    local = run()
    for v in (local, load("contract_test")):
        assert len(v["tests"]) == 9 and v["grid"] == [87, 17]
        assert max(a["max_h"] for a in v["tests"]) < 1e-11
        assert max(max(a["relative"]) for a in v["derivatives"]) < 1e-6
    baseline = load("smooth_t4")
    for key in ("dataset", "n", "v", "test", "device", "torch", "cuda", "checks"):
        assert result[key] == baseline[key]
    assert max(result["chart_vjp"]["differences"]) < 2e-5 and min(result["chart_vjp"]["norms"]) > 0
    seeds = [11, 37, 83, 127, 211]
    modes = ["locked", "learn", "quadratic", "attention"]
    planned = []
    for s in seeds:
        labels = modes.copy()
        random.Random(s).shuffle(labels)
        planned.extend((s, k) for k in labels)
    assert [(v["seed"], v["mode"]) for v in result["results"]] == planned
    old = {(v["seed"], v["mode"]): v for v in baseline["results"]}
    vals = []

    def get(k):
        return [v for v in result["results"] if v["mode"] == k]

    for row in result["results"]:
        mode = row["mode"]
        assert row["device"] == "cuda" and row["parameters"] == {
            "attention": 4756,
            "quadratic": 4906,
        }.get(mode, 5002)
        h = row["history"]
        assert len(h) == 12 and all(0 <= v <= 5000 and 0 < t < 100 for v, t in h)
        assert all(a[1] < b[1] for a, b in zip(h, h[1:]))
        marks = {}
        for i, (v, t) in enumerate(h, 1):
            for n in [95, 97]:
                if v >= 50 * n:
                    marks.setdefault(str(n), i)
        assert marks == {k: p[0] for k, p in row["marks"].items()}
        if mode != "learn":
            ref = old[row["seed"], "attention" if mode == "attention" else "quadratic"]
            assert all(row[k] == ref[k] for k in ("pred", "correct", "marks"))
            assert [v for v, t in h] == [v for v, t in ref["history"]]
        if mode in ("locked", "learn"):
            edit = row["edit"]
            z = np.array(edit["logits"])
            assert z.shape == (2, 24, 2) and np.isfinite(z).all()
            if mode == "locked":
                assert not z.any() and not edit["changed"] and edit["reset"] == row["correct"]
            else:
                assert np.all(z != 0) and abs(edit["reset"] - row["correct"]) <= edit["changed"]
                for pair in z.reshape(-1, 2):
                    a, b = [
                        lo + (hi - lo) * expit(t + logit((v - lo) / (hi - lo)))
                        for (lo, hi), t, v in zip(RANGES, pair, nominal(), strict=True)
                    ]
                    c = physical(a, b)
                    vals.append([a, b, c.coupon, c.alpha])
    for name in modes:
        rows = get(name)
        acc = [v["correct"] / 100 for v in rows]
        print(
            name,
            "accuracy, sd, training s, query ms, time to 95 s, hits 97",
            mean(acc),
            stdev(acc),
            median(v["history"][-1][1] for v in rows),
            median(v["query"] * 1000 for v in rows),
            median(v["history"][v["marks"]["95"][0] - 1][1] for v in rows),
            sum("97" in v["marks"] for v in rows),
        )
    print("ranges", np.min(vals, axis=0), np.max(vals, axis=0))
    print(
        "net vs frozen",
        [a["correct"] - b["correct"] for a, b in zip(get("learn"), get("locked"), strict=True)],
    )
    print(
        "reset mean, changed",
        mean(v["edit"]["reset"] / 100 for v in get("learn")),
        sum(v["edit"]["changed"] for v in get("learn")),
    )


if __name__ == "__main__":
    verify(sys.argv[1] if len(sys.argv) > 1 else None)
