"""Check C1 enclosure, inverse and the paired GPU run without training or a GPU."""

from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import random
from statistics import mean, median, stdev

from check_mnist import verify as original
from invert_proof import verify
from mnist_trial import SEEDS_LARGE
from smooth_package import build_smooth


def read(name):
    return json.loads(Path(name + ".json").read_text())


def check():
    proof = verify(True)
    assert proof == read("smooth_bounds")
    assert min(row["slope_floor_1e6"] for row in proof["rows"]) > 101000
    inverse = read("smooth_roundtrip")
    assert inverse["table"] == proof["table"]
    assert [x["limit"] for x in inverse["rows"]] == [1, 2, 4, 6]
    for x in inverse["rows"]:
        assert x["valid"] == x["total"] == 1024
        assert 0 < x["median"] <= x["p95"] <= x["max"] < 2e-8
        assert 0 < x["forward_max"] < 3e-16
    r = read("smooth_t4")
    raw = json.dumps(r, separators=(",", ":"), allow_nan=False).encode()
    assert (
        sha256(build_smooth().encode()).hexdigest()
        == "6f95845fef5349426b311a6e589fb74d883ce9741948d640c76f81426adfaa20"
    )
    assert len(raw) == 7109
    assert (
        sha256(raw).hexdigest()
        == "f73d08b1539fc44b909c95945e448231bbd329eaf755631e2e0812ad6ec3a5d9"
    )
    ref = original()
    for key in ("dataset", "device", "n", "v", "test"):
        assert r[key] == ref[key]
    for t, tol in [
        (read("smooth_reference")["double"], 1e-11),
        (read("smooth_reference")["float"], 2e-4),
        (r["checks"], 2e-4),
    ]:
        assert set(t) == {"boundary", "vjp", "score", "params"}
        assert all(0 <= u < 2 * tol and 0 <= v < tol for u, v in t.values())
    arms = ["quadratic", "fast", "attention"]
    expected = []
    for s in SEEDS_LARGE:
        names = arms.copy()
        random.Random(s).shuffle(names)
        expected.extend((s, m) for m in names)
    assert expected == [(x["seed"], x["mode"]) for x in r["results"]]
    old = {(x["seed"], x["mode"]): x for x in ref["results"]}
    for x in r["results"]:
        assert x["device"] == "cuda" and x["parameters"] == (
            4756 if x["mode"] == "attention" else 4906
        )
        assert len(x["history"]) == 12 and len(bytes.fromhex(x["pred"])) == 32
        assert 0 <= x["correct"] <= 10000 and x["peak"] > 0 and x["query"] > 0
        marks = {}
        now = 0
        for i, (v, t) in enumerate(x["history"], 1):
            assert 0 <= v <= 5000 and isfinite(t) and t > now
            now = t
            for k in (95, 97):
                if v >= 50 * k:
                    marks.setdefault(str(k), i)
        assert marks == {k: v[0] for k, v in x["marks"].items()}
        assert all(
            0 <= c <= 10000 and (i != 12 or c == x["correct"]) for i, c in x["marks"].values()
        )
        if x["mode"] != "quadratic":
            y = old[x["seed"], x["mode"]]
            assert all(x[k] == y[k] for k in ("correct", "pred", "marks"))
            assert [v for v, t in x["history"]] == [v for v, t in y["history"]]
    for m in arms:
        q = [x for x in r["results"] if x["mode"] == m]
        acc = [x["correct"] / 100 for x in q]
        print(
            m,
            "mean, sd, fit s, query ms, peak MiB",
            mean(acc),
            stdev(acc),
            median(x["history"][-1][1] for x in q),
            median(x["query"] * 1000 for x in q),
            max(x["peak"] for x in q) / 2**20,
        )
        for k in ("95", "97"):
            hit = [
                (x["history"][x["marks"][k][0] - 1][1], x["marks"][k][1] / 100)
                for x in q
                if k in x["marks"]
            ]
            print(
                k,
                "hits, successful median s, test %",
                len(hit),
                median(v[0] for v in hit),
                mean(v[1] for v in hit),
            )
    print(
        "extra correct over bilinear",
        [
            x["correct"] - old[x["seed"], "fast"]["correct"]
            for x in r["results"]
            if x["mode"] == "quadratic"
        ],
    )


if __name__ == "__main__":
    check()
