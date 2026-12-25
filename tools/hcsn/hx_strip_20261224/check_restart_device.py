"""Rebuild the standalone source and audit every CUDA case, including divergences."""

import json
from hashlib import sha256
from pathlib import Path
from statistics import median
from math import sqrt, isfinite
import numpy as np
from restart_device_package import build


def read():
    assert (
        sha256(build().encode()).hexdigest()
        == "21b14a87c9e614d345278668338d186bc7ea49d2d24f74f5dc1a320f8ec9b812"
    )
    data = Path("pool_t4.json").read_bytes()
    assert data.endswith(b"\n") and len(data) == 85806
    assert (
        sha256(data[:-1]).hexdigest()
        == "1ca19bcbd8eb02fbd80774b6ba8d8fcb92f11fccc413968719c8fa5f8431a425"
    )
    d = json.loads(data)
    assert d["device"] == "Tesla T4" and d["cuda"] == "13.0" and d["torch"] == "2.14.1+cu130"
    assert max(d["check"].values()) < 3e-5 and d["check"]["match"] == 0.0
    assert d["start"] > 0 and d["warm"] > 0
    cases = {(s, t, c) for s in (137, 233, 331) for t in (8, 32, 128) for c in (0.0, 0.99)}
    wanted = {(a, 1.0, m) for a in ("clean", "noisy") for m in ("forward", "inverse", "bp")}
    wanted.update(("mean", b, m) for b in (0.0, 0.1) for m in ("forward", "linear", "bp"))
    wanted.add(("mean", 0.0, "guard"))
    records = []
    for row in d["results"]:
        assert row["n"] == 2048 and row["d"] == 4 and row["k"] == 16 and row["device"] == "cuda"
        key = row["seed"], row["t"], row["corr"]
        cases.remove(key)
        lo, hi = row["lo"], row["hi"]
        assert 0 < lo < hi < 1.0 and row["prep"] > 0
        found = set()
        for r in row["rows"]:
            mode, b, m = r["tag"], r["beta"], r["algo"]
            found.add((mode, b, m))
            assert len(r["seconds"]) == 3 and all(0 < x < 100 for x in r["seconds"])
            cap = r["norm"]
            assert cap >= 1.0 - 1e-10
            if b == 1.0:
                assert cap == 1.0
            if b == 0.0:
                assert abs(cap - 1 / sqrt(lo)) < 1e-8
            if b == 0.1:
                assert cap <= 1.1 / (2 * sqrt(0.1)) + 1e-9
            eta = min(1.0, 0.90 / (0.57 * cap)) if m == "guard" else (0.0 if m == "linear" else 1.0)
            assert abs(r["eta"] - eta) < 1e-11
            v = r["values"]
            failed = v is None or v["weight"] > 1e4
            assert r["diverged"] == failed
            if v is not None:
                assert all(isfinite(x) and x >= 0 for x in v.values())
            if mode == "clean" and m in ("inverse", "forward"):
                assert v["weight"] < 1e-5 and v["test_full"] < 1e-5
            if failed:
                assert mode == "mean" and b == 0 and row["corr"] == 0.99
                assert m == "bp" or (m == "forward" and row["t"] == 128)
            records.append(
                dict(**r, t=row["t"], corr=row["corr"], prep=row["prep"], seed=row["seed"])
            )
        assert len(row["rows"]) == len(found) == 13 and found == wanted
    assert not cases and len(records) == 234
    assert sum(z["diverged"] for z in records) == 12
    return records


def report(v):
    for seq in (8, 32, 128):
        for family in ("clean", "noisy", "mean"):
            for corr in ((0.0, 0.99) if family == "mean" else (None,)):
                rows = [
                    x
                    for x in v
                    if x["t"] == seq and x["tag"] == family and (corr is None or x["corr"] == corr)
                ]
                for b, k in sorted({(r["beta"], r["algo"]) for r in rows}):
                    a = [r for r in rows if (b, k) == (r["beta"], r["algo"])]
                    ok = [r for r in a if not r["diverged"]]
                    stats = [
                        1000 * median(median(r["seconds"]) for r in a),
                        1000 * median(r["prep"] + median(r["seconds"]) for r in a),
                    ]
                    if ok:
                        stats += [
                            median(r["values"][v] for r in ok)
                            for v in ("weight", "train", "test_full", "test_mean")
                        ]
                    print(seq, family, corr, b, k, len(a) - len(ok), *np.round(stats, 9))


if __name__ == "__main__":
    report(read())
