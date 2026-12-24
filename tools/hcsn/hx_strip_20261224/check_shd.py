"""Audit the official and speaker-weighted splits without downloading the spike files."""

from hashlib import sha256
import json
import math
from pathlib import Path
import random
from statistics import mean, median

SEEDS = (11, 37, 83, 127, 211)
PARAMS = {
    "hcsn": 6260,
    "fixed": 6260,
    "shuffled": 6260,
    "lif": 6164,
    "tanh": 6164,
    "attention": 6200,
    "write": 6260,
    "readout": 6260,
    "linear": 11220,
    "dual": 6164,
    "fresh": 6164,
    "call": 6164,
    "put": 6164,
    "point": 6164,
}
SOURCES = {
    "shd_bench.py": "ac6ac2938a273ba164833773a593815b88ce52f158f2c05d76680de1d2cebdcd",
    "shd_bins.py": "2ba7ecbdb38e8c6ba21c1b3a9dbc01f5c92f873ab0158067f30eb34b3e24210c",
    "shd_counts.json": "f1eb954dcfb88c266489b3eab1d5a4d4578abaae7310e506cb059a5b990a4a22",
    "shd_a.json": "5abf14c6b384b96b48f4d166ed33bff23c542a8f064fc228a2bdf117868aafb8",
    "shd_b.json": "0769cb7af676ee148d9dfe7fe5a9b24d51e0643a28b3facec1e0be87ccb7ac40",
    "shd_c.json": "317f6f74a823469f387262b829efaa1833336a542dc7d7e314c8f4cabef34ff4",
}


def evaluate(rows, n, methods, shift):
    assert sum(n) == 2264 and n[4:6] == [900, 940]
    keys = []
    for seed in SEEDS:
        plan = list(methods)
        random.Random(seed + shift).shuffle(plan)
        keys.extend((seed, tag) for tag in plan)
    for key, r in zip(keys, rows, strict=True):
        method = r["method"]
        assert key == (r["seed"], method) and r["n"] == PARAMS[method]
        assert min(r["fit"], r["query"], r.get("wall", 1.0)) > 0
        assert len(bytes.fromhex(r["pred"])) == 32
        assert sum(r["speakers"]) == r["correct"]
        assert all(0 <= x <= b for x, b in zip(r["speakers"], n, strict=True))
        if method in ("linear", "readout", "write"):
            assert not r["losses"] and max(r["check"]) < 0.001
        else:
            assert len(r["losses"]) == 12 and all(math.isfinite(y) and y > 0 for y in r["losses"])
            assert r["check"] is None
    for method in methods:
        a = [r for r in rows if r["method"] == method]
        den = sum(n)
        un = sum(n[4:6])

        def correct(r):
            return sum(r["speakers"][4:6])

        print(
            method,
            "all, new, seen, equal, 4, 5",
            *(
                round(100 * mean(f(r) for r in a), 3)
                for f in [
                    lambda r: r["correct"] / den,
                    lambda r: correct(r) / un,
                    lambda r: (r["correct"] - correct(r)) / (den - un),
                    lambda r: mean(x / k for x, k in zip(r["speakers"], n, strict=True)),
                    lambda r: r["speakers"][4] / n[4],
                    lambda r: r["speakers"][5] / n[5],
                ]
            ),
            "cpu",
            *(round(median(r[q] for r in a), 5) for q in ["fit", "query"])
        )
        if method == "linear":
            assert len({r["pred"] for r in a}) == 1


def review():
    for p, h in SOURCES.items():
        assert sha256(Path(p).read_bytes()).hexdigest() == h, p
    info = json.loads(Path("shd_counts.json").read_text())
    for split, n, events in [("train", 8156, 63993588), ("test", 2264, 18631462)]:
        a = info[split]
        assert (
            a["samples"] == sum(a["classes"]) == sum(a["speakers"]) == n and len(a["classes"]) == 20
        )
        assert (
            a["events"] == events
            and a["outside"] == 0
            and 0 <= a["min_time"] <= a["max_time"] < 1.4
        )
        assert a["max_count"] < 65536 and len(a["digest"]) == 3
    assert [i for i, n in enumerate(info["train"]["speakers"]) if not n] == [4, 5]
    entries = []
    for suffix in "abc":
        d = json.loads(Path("shd_" + suffix + ".json").read_bytes())
        assert d["threads"] == 1 and d["mode"] == "SHD" and min(d["load"], d["setup"]) > 0
        assert d["chart"] == "b83dbe1265c2ad41a7f5ec05fe4458e45e331c0f48f2c366c55f2c52a4a48115"
        entries.extend(d["results"])
    evaluate(entries, info["test"]["speakers"], list(PARAMS)[:9], 0)
    return entries


if __name__ == "__main__":
    review()
