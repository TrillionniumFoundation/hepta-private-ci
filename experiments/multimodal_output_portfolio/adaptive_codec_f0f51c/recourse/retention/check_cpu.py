"""Check every portable time, median, shape, forward and gradient comparison."""

import hashlib
import json
from pathlib import Path

import numpy as np

import bundle
import speed

SOURCE = "d096521ae66b1561496dccc36f1c0b5f3ddb86a1dcdb8d3c62054f01a0a39d92"
RESULT = "42371efba5ca9ce4a91ee1a877b3ef2d8634dd14eee03f7dbe36370f337ec526"


def verify():
    artifact = Path(__file__).with_name("portable_cpu_v1.json").read_bytes()
    if (
        hashlib.sha256(bundle.package()).hexdigest() != SOURCE
        or hashlib.sha256(artifact).hexdigest() != RESULT
    ):
        raise ValueError("source or result drift")
    r = json.loads(artifact)
    if (
        not r["synthetic"]
        or r["device"] != "cpu"
        or len(r["runs"]) != 20
        or tuple(r["keys"]) != speed.KEYS
    ):
        raise ValueError("run version")
    worst = 0.0
    wins = {k: 0 for k in speed.METHODS}
    for kind in ("hepta", "direct"):
        for n in (128, 1024):
            for case in speed.SITUATIONS:
                row = r["runs"][f"{kind}-{n}-{case}"]
                keep, w = speed.covers(n, case)
                _, missing = speed.retained.support(w, keep)
                mask = missing.any(axis=1)
                repair = (
                    speed.ancestors(missing[mask]).sum(0) if mask.any() else np.zeros(5)
                )
                for method in speed.METHODS:
                    x = row[method]
                    times = np.array(x["time"])
                    if (
                        times.shape != (6, 4)
                        or not np.isfinite(times).all()
                        or times.min() <= 0
                    ):
                        raise ValueError("bad observations")
                    np.testing.assert_array_equal(np.median(times, axis=0), x["median"])
                    np.testing.assert_allclose(
                        times[:, 0] + times[:, 1], times[:, 2], atol=1e-9, rtol=0
                    )
                    expected = {
                        "full": np.zeros(5),
                        "replay": speed.ancestors(w).sum(0),
                        "predict": repair,
                    }
                    np.testing.assert_array_equal(x["extra"], expected[method])
                    observed = {
                        "full": np.full(5, n),
                        "replay": expected["replay"],
                        "predict": keep.sum(0) + repair,
                    }
                    np.testing.assert_array_equal(x["with_graph"], observed[method])
                    if not (
                        0 <= x["delta_grad"] < 1e-12
                        and 0 <= x["replay_error"] < 1e-12
                        and 0 <= x["delta_u"] < 1e-12
                    ):
                        raise ArithmeticError("mismatch")
                    worst = max(worst, x["delta_grad"])
                wins[min(speed.METHODS, key=lambda m, r=row: r[m]["median"][2])] += 1
    return worst, wins


if __name__ == "__main__":
    print(verify())
