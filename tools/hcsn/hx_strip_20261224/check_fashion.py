"""Audit transfer to a second image domain. Select budgets using validation only."""

from statistics import mean, median, stdev
import json
import random

from check_chart import digest, load
from fashion_package import DATA, BUDGETS, FASHION, build_fashion

SEEDS = [11, 37, 83, 127, 211]
LEVELS = [75, 80, 85, 90]


def verify():
    report = load("fashion_t4")
    raw = json.dumps(report, separators=(",", ":"), allow_nan=False).encode()
    assert (
        digest(build_fashion().encode())
        == "5ffb176c1934f11681d506d02e0e5ff65bf2c426c821e496f67013e9c741ed27"
    )
    assert (
        digest(raw) == "746e9ea0f6be9aaf21dfc24154317c25eebebd58a9b3ee074f94f70311bca96d"
        and len(raw) == 39014
    )
    assert report["dataset"] == DATA and len(set(DATA)) == 4
    ref = load("prefix_t4")
    for k in ("device", "torch", "cuda", "n", "v", "test", "checks"):
        assert report[k] == ref[k]
    planned = []
    for seed in SEEDS:
        modes = FASHION.copy()
        random.Random(seed).shuffle(modes)
        planned.extend((seed, m) for m in modes)
    rows = report["results"]
    assert [(v["seed"], v["mode"]) for v in rows] == planned
    index = {(v["seed"], v["mode"]): v for v in rows}
    for r in rows:
        kind, a, steps = r["mode"].split("_")
        n = int(steps)
        assert r["steps"] == n and r["examples"] == min(n * 512, 55000)
        assert r["parameters"] == 4940 and r["device"] == "cuda"
        assert 0 <= r["correct"] <= 10000 and len(bytes.fromhex(r["pred"])) == 32
        h = r["history"]
        assert [e for e, k, t in h] == (
            [0] if a == "write" else list(range(1, 13)) if a == "full" else [1]
        )
        assert all(0 <= k <= 5000 and t > 0 for e, k, t in h)
        assert all(u[2] < v[2] for u, v in zip(h, h[1:]))
        assert {
            str(d): next(e for e, k, t in h if k >= 50 * d)
            for d in LEVELS
            if max(k for e, k, t in h) >= 50 * d
        } == {k: z[0] for k, z in r["marks"].items()}
        for e, correct in r["marks"].values():
            if e == h[-1][0]:
                assert correct == r["correct"]
        if a == "write":
            assert 0 < r["program"]["fraction"] <= 1.000001
            assert abs(r["program"]["fraction"] - r["program"]["optimum"]) < 1e-9
            assert r["program"]["design"] < 1e-3 and r["program"]["write"] < 3e-4
        else:
            assert r["program"] is None
        if kind == "boundary" and a == "full":
            first = index[r["seed"], "boundary_bp_108"]
            assert h[0][:2] == first["history"][0][:2]
            for key, p in first["marks"].items():
                assert p == r["marks"][key]
    for label in FASHION:
        c = [r for r in rows if r["mode"] == label]
        acc = [v["correct"] / 100 for v in c]
        print(
            label,
            mean(v["history"][-1][1] / 50 for v in c),
            mean(acc),
            stdev(acc),
            median(v["history"][-1][2] for v in c),
            [sum(str(k) in v["marks"] for v in c) for k in LEVELS],
        )
        if "_full_" in label:
            for k in LEVELS:
                ok = [v for v in c if str(k) in v["marks"]]
                if ok:
                    print(
                        "first",
                        k,
                        len(ok),
                        median(next(t for e, w, t in v["history"] if w >= 50 * k) for v in ok),
                        mean(v["marks"][str(k)][1] / 100 for v in ok),
                    )
    for style in ("write", "bp"):
        for k in LEVELS:
            for n in BUDGETS:
                c = [index[s, f"boundary_{style}_{n}"] for s in SEEDS]
                if all(str(k) in v["marks"] for v in c):
                    print(
                        style,
                        k,
                        n,
                        median(v["history"][0][2] for v in c),
                        mean(v["correct"] / 100 for v in c),
                    )
                    break


if __name__ == "__main__":
    verify()
