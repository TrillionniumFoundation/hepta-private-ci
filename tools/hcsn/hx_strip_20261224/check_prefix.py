"""Verify all independent budgets, comparisons, full-size replays and selected medians."""

from statistics import median, mean, stdev
import random
import json
from check_chart import digest, load
from prefix_package import build_prefix

BUDGETS = [7, 14, 27, 54, 108]
SEEDS = [11, 37, 83, 127, 211]


def verify():
    obj = load("prefix_t4")
    before = load("span_t4")
    assert (
        digest(build_prefix().encode())
        == "39b4dc33bba087fc40e3e588b89a3d3891bcfceb9658d5afa5d8e1b48236f446"
    )
    raw = json.dumps(obj, separators=(",", ":"), allow_nan=False).encode()
    assert (
        len(raw) == 27657
        and digest(raw) == "a7a3b0006ff6ae59348d0816151809db6b254259c91afa559841d754fda79df8"
    )
    assert all(
        obj[k] == before[k]
        for k in ("dataset", "n", "v", "test", "device", "torch", "cuda", "checks")
    )
    expected = []
    for s in SEEDS:
        choices = [
            f"{a}_{k}"
            for k in BUDGETS
            for a in ["write", "prefix", "whole"]
            if (a, k) != ("whole", 108)
        ]
        random.Random(s).shuffle(choices)
        expected.extend((s, m) for m in choices)
    rows = obj["results"]
    assert [(v["seed"], v["mode"]) for v in rows] == expected
    old = {(v["seed"], v["mode"]): v for v in before["results"]}
    index = {(v["seed"], v["mode"]): v for v in rows}
    for v in rows:
        a, n = v["mode"].split("_")
        m = int(n)
        assert v["steps"] == m and v["parameters"] == 4940 and v["device"] == "cuda"
        assert v["examples"] == (55000 if a == "whole" else min(55000, m * 512))
        ((epoch, num, t),) = v["history"]
        assert t > 0 and epoch == int(a != "write") and 0 <= num <= 5000
        assert 0 <= v["correct"] <= 10000 and len(bytes.fromhex(v["pred"])) == 32
        assert v["marks"] == {
            str(k): [epoch, v["correct"]] for k in (90, 95, 96, 97, 98) if num >= 50 * k
        }
        if a == "write":
            assert v["program"]["design"] < 1e-3 and v["program"]["write"] < 3e-4
        else:
            assert v["program"] is None
        if m == 108:
            w = old[v["seed"], "local_boundary_" + ("write" if a == "write" else "bp")]
            assert w["history"][0][:2] == [epoch, num]
            if a == "write":
                assert v["pred"] == w["pred"] and v["program"] == w["program"]
            else:
                assert w["marks"]["95"] == [1, v["correct"]]
    for style in ("write", "prefix", "whole"):
        first = {}
        for n in BUDGETS:
            a = "prefix" if style == "whole" and n == 108 else style
            c = [index[s, f"{a}_{n}"] for s in SEEDS]
            acc = [v["correct"] / 100 for v in c]
            counts = [sum(str(k) in v["marks"] for v in c) for k in [95, 96, 97]]
            times = [v["history"][0][2] for v in c]
            print(
                style,
                n,
                mean(v["history"][0][1] / 50 for v in c),
                mean(acc),
                stdev(acc),
                median(times),
                counts,
            )
            for k, count in zip((95, 96, 97), counts):
                if count == 5:
                    first.setdefault(k, (n, median(times), mean(acc)))
        print(style, "first by budget", first)


if __name__ == "__main__":
    verify()
