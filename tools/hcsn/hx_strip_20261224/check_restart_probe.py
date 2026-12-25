"""Audit the one-number observation comparisons, including the linear Bayes comparator."""

from pathlib import Path
from hashlib import sha256
import json
import math
import numpy as np
from restart_probe_package import build


def validate():
    assert (
        sha256(build().encode()).hexdigest()
        == "260322e7d3a94758bf302c0c9f06d62c88cdac22bb434b191fe97ccb2172f31d"
    )
    raw = Path("probe_t4.json").read_bytes()
    assert (
        len(raw) == 86809
        and raw[-1:] == b"\n"
        and sha256(raw[:-1]).hexdigest()
        == "64299eeb7b4373bea1ddba43b021e248634b4b64e149f4c7ec4bae50599f766b"
    )
    record = json.loads(raw)
    assert record["device"] == "Tesla T4" and record["cuda"] == "13.0"
    assert record["start"] > 0 and record["warmup"] > 0 and max(record["check"].values()) < 3.0e-5
    seeds = (419, 547, 677, 757, 859, 971)
    pending = {(s, b) for s in seeds for b in (False, True)}
    by = {}
    names = {"mean", "random", "one", "walsh"}
    for r in record["results"]:
        seed, b = r["seed"], r["noise"]
        pending.remove((seed, b))
        assert (
            r["n"] == 2048
            and r["t"] == 128
            and r["k"] == 16
            and r["steps"] == 12
            and r["device"] == "cuda"
        )
        assert set(r["diagnostics"]) == names
        for key, a in r["diagnostics"].items():
            assert 0 <= a["maxnorm"] < 1.0e-6 and a["largest"] > a["smallest"] > 0
            assert (a["isotropic"] < 1.0e-5) == (key in ("walsh", "one"))
            assert (
                0.49 / (0.49 + a["largest"]) <= a["linear_bayes"] <= 0.49 / (0.49 + a["smallest"])
            )
        methods = {"linear", "secant", "full", "tangent"}
        if b:
            methods |= {"full_reg", "secant_reg"}
        assert set(r["rows"]) == {key + "." + k for key in names for k in methods} | {
            "one.shift",
            "all.direct",
        }
        for key, z in r["rows"].items():
            typ, method = key.split(".")
            assert z["flags"] == 0 and z["seconds"] > 0
            assert min(z[f] for f in ("weight", "full", "test", "obs", "ratio")) >= 0
            assert abs(z["ratio"] - z["weight"] ** 2 * r["truth_scale"]) < 1.0e-6
            assert z["reverse"] == (12 if method.startswith("full") else 0)
            if method in methods and method != "linear":
                assert z["point"] == (36 if method.startswith("secant") else 0)
                assert z["increase"] == 0 and z["last"] <= z["first"]
                assert abs(z["penalty"] - (0.49 / 2048 if method.endswith("_reg") else 0)) < 1.0e-12
                assert 25 <= z["calls"] <= 277
            elif method == "shift":
                assert z["calls"] == 127 and z["point"] == 128
            if not b:
                assert z["weight"] < 3.0e-5
                if typ != "mean":
                    assert z["weight"] < 1.0e-6
        if seed in by:
            assert r["truth_scale"] == by[seed]["truth_scale"]
            for q in names:
                for label, v in r["diagnostics"][q].items():
                    assert abs(v - by[seed]["diagnostics"][q][label]) < 1.0e-8
        by[seed] = r
    assert not pending
    return record["results"]


def show(data):
    clean = [v for v in data if not v["noise"]]
    noisy = [v for v in data if v["noise"]]
    for k in sorted(noisy[0]["rows"]):
        rows = [v["rows"][k] for v in noisy]
        values = [
            np.median([r[key] for r in rows])
            for key in ("obs", "weight", "test", "full", "seconds", "calls")
        ]
        risk = math.sqrt(np.mean([r["ratio"] for r in rows]))
        worst = max((v["rows"][k]["weight"] for v in clean if k in v["rows"]), default=None)
        print(k, *np.round(values + [risk], 6), worst)
    for key in ("mean", "random", "one", "walsh"):
        r = [a["diagnostics"][key] for a in noisy]
        print(
            key,
            "linear risk",
            math.sqrt(np.mean([z["linear_bayes"] for z in r])),
            "mean eigenvalue extremes",
            np.mean([z["smallest"] for z in r]),
            np.mean([z["largest"] for z in r]),
        )


if __name__ == "__main__":
    show(validate())
