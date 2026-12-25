"""Audit the high-correlation solves and test the projected error bound on small matrices."""

import json
import math
from hashlib import sha256
from pathlib import Path
import numpy as np
from restart_solve_package import build


def validate():
    assert (
        sha256(build().encode()).hexdigest()
        == "d311e1ef8cf10c067f98d633ab36fee7335ebb49cf55b84f0ea72950937bb52a"
    )
    s = Path("solve_t4.json").read_bytes()
    assert s[-1:] == b"\n" and len(s) == 76681
    assert (
        sha256(s[:-1]).hexdigest()
        == "4a78793d631dbfc2fde6e2e1b251249436ae5aa907dc5a1204b36f498adcfce6"
    )
    doc = json.loads(s)
    assert doc["device"] == "Tesla T4" and doc["cuda"] == "13.0"
    assert doc["start"] > 0 and doc["warmup"] > 0 and max(doc["check"].values()) < 3.0e-5
    tests = {(s, t, False) for s in (137, 233, 331, 419, 547, 677) for t in (8, 32, 128)}
    tests.update((s, 128, True) for s in (419, 547, 677))
    solvers = set("raw line mix bp tangent secant full".split())
    for v in doc["results"]:
        assert v["n"] == 2048 and v["k"] == 16 and v["steps"] == 12 and v["device"] == "cuda"
        tests.remove((v["seed"], v["t"], v["noise"]))
        assert set(v["rows"]) == solvers and v["prep"] > 0
        for k, z in v["rows"].items():
            assert z["seconds"] > 0 and z["flags"] == 0
            assert len(z["trend"]) == 13 and z["trend"][0] == 1.0
            assert z["reverse"] == (12 if k in ("bp", "full") else 0)
            assert z["point"] == (36 if k == "secant" else 0)
            assert all(x >= 0 and math.isfinite(x) for x in z["trend"])
            assert z["divergent"] == (z["weight"] > 1e4) == (k == "raw" and v["t"] == 128)
            assert abs(z["trend"][-1] - z["train"]) < 1.0e-5 * z["train"] + 1e-9
            if k in ("raw", "mix"):
                assert z["calls"] == 13
            else:
                assert z["increases"] == 0 and 25 <= z["calls"] <= 277
                assert max(np.diff(z["trend"])) < 1.0e-6
            if k in ("tangent", "secant", "full") and not v["noise"]:
                assert max(z["full"], z["weight"], z["test"]) < 6.0e-5
    assert not tests
    return doc["results"]


def matrices():
    rng = np.random.default_rng(4132)
    for n in (5, 10, 20):
        for i in range(64):
            a = rng.normal(size=(n * 3, n))
            p = a + rng.normal(size=a.shape) * 0.035
            f = rng.normal(size=n)
            mu = (i % 10) * 0.05
            tau = np.linalg.svd(p, compute_uv=False)[-1]
            r = a @ f
            x = np.linalg.solve(p.T @ p + mu * np.eye(n), p.T @ r)
            upper = mu / (tau * tau + mu) + np.linalg.norm(a - p, 2) / tau
            assert np.linalg.norm(f - x) <= upper * np.linalg.norm(f) + 1e-12
            assert np.linalg.norm(p.T @ (r - p @ x) - mu * x) < 1e-10


def summary(rows):
    for t in (8, 32, 128):
        for noise in ((False, True) if t == 128 else (False,)):
            for k in sorted(rows[0]["rows"]):
                items = [row for row in rows if row["t"] == t and row["noise"] == noise]
                y = [a["rows"][k] for a in items]
                extra = np.median([a["prep"] + a["rows"][k]["seconds"] for a in items])
                stats = [
                    np.median([q[f] for q in y])
                    for f in (
                        "train",
                        "weight",
                        "test",
                        "full",
                        "seconds",
                        "calls",
                        "point",
                        "reverse",
                    )
                ]
                print(t, noise, k, *np.round(stats + [extra, max(q["weight"] for q in y)], 10))


if __name__ == "__main__":
    matrices()
    summary(validate())
