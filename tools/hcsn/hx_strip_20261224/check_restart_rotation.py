"""Verify T4 and source identities, design pairing, method census and risk statistics."""

from hashlib import sha256
import json
import math
from pathlib import Path
import numpy as np
from restart_rotation_package import build


def verify():
    assert (
        sha256(build().encode()).hexdigest()
        == "b7b5b154e8f552f1dd874aa218114b0a9cc8d6a7374a551ec8b77ddf1d528302"
    )
    raw = Path("rotation_t4.json").read_bytes()
    assert len(raw) == 31979 and raw.endswith(b"\n")
    assert (
        sha256(raw[:-1]).hexdigest()
        == "fc9474e85570d8d4f781393664fe613a78c7e705e6051639b2f524741f5b759d"
    )
    obj = json.loads(raw)
    assert (
        obj["device"] == "Tesla T4"
        and obj["cuda"] == "13.0"
        and max(obj["check"].values()) < 3.0e-5
    )
    assert min(obj["start"], obj["warmup"]) > 0
    inputs = {(t, f) for t in (1, 7, 32, 128) for f in (0.1, 1.0, 16.0)}
    for a in obj["tests"]:
        inputs.remove((a["t"], a["amplitude"]))
        assert all(0 <= a[k] <= 1.0e-6 for k in ("teacher", "inverse", "parallel"))
    assert not inputs
    pending = {(x, b) for x in (1117, 1259, 1361, 1451, 1511, 1619) for b in (False, True)}
    hist = {}
    for a in obj["results"]:
        seed = a["seed"]
        b = a["noise"]
        pending.remove((seed, b))
        if seed in hist:
            assert a["scale"] == hist[seed]
        hist[seed] = a["scale"]
        assert a["device"] == "cuda" and (a["n"], a["t"], a["k"], a["steps"]) == (2048, 128, 16, 12)
        suffix = "_reg" if b else ""
        solvers = {g + "." + s + suffix for g in ("mean", "one") for s in ("full", "secant")}
        solvers |= {"one." + s for s in ("raw", "scan", "shift", "iter5", "iter12")}
        assert set(a["rows"]) == solvers
        assert a["diff"]["iter12"] < 1.0e-7 and a["diff"]["iter5"] < 4.0e-5
        assert a["diff"]["shift"] < (0.012 if b else 1.0e-7)
        for key, r in a["rows"].items():
            assert r["flags"] == 0 and r["seconds"] > 0
            assert r["reverse"] == (12 if "full" in key else 0)
            assert abs(r["ratio"] - r["wt"] ** 2 * a["scale"]) < 1.0e-6
            if "penalty" in r:
                assert r["increase"] == 0 and r["last"] <= r["first"]
            if not b and key != "one.raw":
                assert r["wt"] < (4.0e-5 if key == "one.iter5" else 2.0e-6)
    assert not pending
    rows = obj["population"]
    assert [a["seed"] for a in rows] == list(range(54461, 54477))
    for r in rows:
        assert r["t"] == 128 and r["k"] == 4096 and r["fit"] < 2.0e-6 and r["seconds"] > 0
        assert r["gain"] < 1 / (0.983 * 0.7563018)
        assert r["second"] >= r["first"] ** 2 / r["k"]
    n = sum(a["k"] for a in rows)
    first = sum(a["first"] for a in rows) / n
    second = sum(a["second"] for a in rows) / n
    assert n == 65536 and math.sqrt(first) < 0.23540
    print(
        n,
        math.sqrt(first),
        math.sqrt((second - first**2) / (n - 1)),
        max(v["fit"] for v in rows),
        max(v["gain"] for v in rows),
        np.median([r["seconds"] for r in rows]),
    )
    return obj["results"]


def show(rows):
    for noise in (False, True):
        subset = [r for r in rows if r["noise"] == noise]
        for name in sorted(subset[0]["rows"]):
            r = [a["rows"][name] for a in subset]
            print(
                noise,
                name,
                *[np.median([a[k] for a in r]) for k in ("wt", "full", "mean", "seconds")],
                np.sqrt(np.mean([a["ratio"] for a in r])),
                max(a["wt"] for a in r)
            )


if __name__ == "__main__":
    show(verify())
