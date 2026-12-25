"""Check the log error budget and the history whose rare observed successor disappears."""

import argparse
from fractions import Fraction as F
from pathlib import Path
import json
import numpy as np
import restart_tail as m


def analytic():
    # All available powers and nonempty row sizes. Include the first positive lattice jump.
    for step in range(19):
        weight = 1 << step
        scaled = F(weight, 8)
        for total in (1, 2, 31, 1023):
            exact = F(m.SCALE) / (total + scaled)
            assert exact > 500_000_000
            for y in (0, min(1, total - 1), total // 2, total - 1):
                a = m.core.integer(0, y, total, weight)
                b = m.core.integer(0, y + 1, total, weight)
                z = m.core.integer(0, total, total, weight)
                assert b > a and abs((b - a) - exact) <= 1
                eps = abs(F((b - a) * total, z) - 1)
                assert eps <= F(3, 2) / (exact - F(1, 2))
    assert 0.24 * 1.0375 + 0.25 * 1.0746 < 0.518


def witness(rec):
    d = rec["offset"]
    # Sequence A B A^(T-2). Last position queries A^h, each having n_h past hits.
    # At h=1, A occurs at the initial position and T-3 times before the last A.
    T = 1024
    n = [T - 2] + [T - 2 - h for h in range(2, 9)]
    rare = F(1, 10**60)
    missing = F(1, 10**40)
    for h, N in enumerate(n):
        lam = F(2) ** max(-3, d + 2 - h)
        rare = (int(h == 0) + lam * rare) / (N + lam)
        missing = lam * missing / (N + lam)
    assert abs(float(rare) / rec["exact"] - 1) < 1.0e-14
    assert abs(float(missing) / rec["unseen"] - 1) < 1.0e-14
    assert rec["separate"][2] <= m.bounds(T, d)["log"] + 1.0e-13
    if d == 6:
        assert rec["pooled"][0] < 1.0e-68 and rec["exact"] > 1.0e-16 and rec["floor"][0] > 5.0e-14


def inspect(obj):
    ref = json.loads(Path("cdf_validation.json").read_text())
    d = json.loads(Path("restart_tail.json").read_text())
    assert d["object"] == m.core.OBJECT == ref["object"]
    assert d["cells"] == 286000 and [a["offset"] for a in d["stress"]] == [-3, 2, 6, 13]
    for a in d["stress"]:
        witness(a)
    if obj:
        lib = m.library(obj)
        assert m.small(lib) == d["cells"]
        for a, b in zip(m.stress(lib), d["stress"], strict=True):
            assert a["offset"] == b["offset"]
            for k in ("floor", "pooled", "separate"):
                assert np.allclose(a[k], b[k], rtol=1e-10, atol=0.0)
    for r, s in zip(d["runs"], ref["runs"], strict=True):
        for key in ("n", "t", "key"):
            assert r[key] == s[key]
        assert r["bound"] == m.bounds(r["t"], s["offset"])
        assert set(r["methods"]) == {"floor", "pooled", "separate"}
        for name, record in r["methods"].items():
            q = record["scores"]
            assert record["stats"] == [s[k] for k in ("calls", "nonempty", "matched")] + [
                12002 + 776 * (name != "floor")
            ]
            assert (
                record["minimum"] > 0 and record["normal"] < 1.0e-12 and min(record["timing"]) > 0
            )
            assert record["gaps"]["mismatch"] < 1.0e-8
            assert set(q) == {"online", "z", "zt", "strong", "posterior", "hedge"}
            for k, a in q.items():
                assert a["changes"] == a["unlocked"] == 0
                if k in s["results"]:
                    old = s["results"][k]
                    assert a["digest"] == old["digest"] and a["right"] == old["ref"]
                    assert a["before"] == old["old"]
                    if name == "floor":
                        assert a["bpc"] == old["bpc"] and a["maximum"] == old["error"]
            if name == "separate":
                assert q["online"]["log"] < r["bound"]["log"]
                assert q["z"]["log"] < r["bound"]["gate"]
                assert max(a["log"] for a in q.values()) < 4e-11
                assert max(abs(a["bpc"] - a["before"]) for a in q.values()) < 5e-15
        print(r["key"], r["t"], [a["scores"]["online"]["log"] for a in r["methods"].values()])


if __name__ == "__main__":
    analytic()
    p = argparse.ArgumentParser()
    p.add_argument("--object")
    inspect(p.parse_args().object)
