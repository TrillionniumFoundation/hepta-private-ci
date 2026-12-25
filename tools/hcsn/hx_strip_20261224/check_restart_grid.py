"""Verify all coordinate choices, test causal predictions against independent Bayesian updates."""

import argparse
import json
from pathlib import Path
import numpy as np
import restart_grid as g
from restart_grid import m, GRID


def toy():
    rng = np.random.default_rng(70211)
    for t in (1, 7, 29):
        v = 5
        x = rng.integers(0, v, size=(3, t))
        x[0] = 1
        p = rng.uniform(size=(x.size, v))
        p /= p.sum(1, keepdims=True)
        c, _ = m.counts(x, v)
        n = c.sum(-1, dtype=np.int64)
        independent = np.stack([m.adapt(p, c, n, d) for d in GRID[:-1]] + [p])
        mix = g.predict(x, p, c, n, None)
        for row in range(len(x)):
            w = np.ones(len(GRID)) / len(GRID)
            for j in range(t):
                preds = independent[:, row * t + j, :]
                assert abs(w @ preds - mix[row * t + j]).max() < 1.0e-13
                if j < t - 1:
                    w *= preds[:, x[row, j + 1]]
                    w /= w.sum()
        plan = [1, 3, 13, None, None, 5, -3, 0]
        for chosen in (plan, None):
            b = g.predict(x, p, c, n, chosen)
            if chosen:
                assert abs(b - g.one(p, c, n[:, :, None], chosen)).max() < 1.0e-13
            for s in {1, t // 2, t - 1}:
                if s == 0:
                    continue
                x1 = x.copy()
                x1[:, s:] = (x1[:, s:] + 1) % v
                c1, _ = m.counts(x1, v)
                u = g.predict(x1, p, c1, c1.sum(2, dtype=np.int64), chosen)
                assert abs((b - u).reshape(len(x), t, v)[:, :s]).max() < 1.0e-14


def check(doc, key, ref):
    assert doc["sha"] == ref["setup"]["sha"] and doc["key"] == key
    for case, old in zip(doc["cases"], ref["cases"], strict=True):
        t = case["t"]
        assert case["n"] == old["n"] and t == old["t"]
        v = case["validation"]
        loss = v["loss"]
        assert len(loss) == len(GRID) and abs(loss[-1] - old["validation"]["base"]) < 1.0e-12
        assert abs(np.array(loss[: len(m.GRID)]) - old["validation"]["values"]).max() < 1.0e-12
        curr = min(loss)
        best = GRID[np.argmin(loss)]
        assert v["scalar"] == [best] * 8 and best in range(-2, 13)
        assert abs(v["fits"]["scalar"]["bits"] - curr) < 1.0e-12
        plan = v["scalar"].copy()
        assert len(v["trace"]) == 32
        for i, (h, a, b, z) in enumerate(v["trace"]):
            assert h == (i % 8 if (i // 8) % 2 == 0 else 7 - i % 8)
            assert a == plan[h] and len(z) == len(GRID)
            assert abs(z[GRID.index(a)] - curr) < 1.0e-12
            assert b == (a if min(z) == curr else GRID[np.argmin(z)])
            plan[h] = b
            curr = min(z)
        assert plan == v["order"] and abs(curr - v["fits"]["order"]["bits"]) < 1.0e-12
        assert v["mixture"] is None and v["bounds"]["error"] < 1.0e-8
        assert set(case["results"]) == set(g.MODES)
        for name, r in case["results"].items():
            scores = r["scores"]
            for method, z in scores.items():
                assert z["n"] == t * case["n"] and 0 < z["right"] < z["n"]
                assert len(bytes.fromhex(z["digest"])) == 32
            assert scores["frozen"]["digest"] == old["results"]["frozen"]["digest"]
            for method, s in case["contrasts"][name].items():
                assert s["se"] >= 0 and 0 <= s["better"] <= s["blocks"] == case["n"]
                if "_vs_" in method:
                    target, comp = method.split("_vs_")
                    ref_scores = (
                        old["results"]
                        if comp == "previous"
                        else case["results"]["scalar"]["scores"]
                    )
                    diff = scores[target]["bpc"] - ref_scores[target]["bpc"]
                else:
                    diff = scores["z"]["bpc"] - scores[method]["bpc"]
                assert abs(s["mean"] - diff) < 1e-11
            assert r["posterior"]["gap_max"] <= np.log2(9) + 1e-8
            if name == "mixture":
                assert (
                    r["offsets"]["error"] < 1.0e-8 and r["offsets"]["worst"] < np.log2(18) + 1.0e-8
                )
                assert abs(r["offsets"]["bits"][-1] - scores["frozen"]["bpc"]) < 1e-11
                assert (
                    abs(
                        r["offsets"]["bits"][GRID.index(best)]
                        - case["results"]["scalar"]["scores"]["online"]["bpc"]
                    )
                    < 1e-11
                )
        print(
            key,
            t,
            best,
            plan,
            [round(case["results"][k]["scores"]["z"]["bpc"], 6) for k in g.MODES],
        )


def reproduce(a, b):
    if isinstance(a, dict):
        assert set(a) == set(b)
        for k, item in a.items():
            if k not in {"elapsed", "infer"}:
                reproduce(item, b[k])
    elif isinstance(a, list):
        for r, s in zip(a, b, strict=True):
            reproduce(r, s)
    elif isinstance(a, float):
        assert abs(a - b) < 1.0e-9
    else:
        assert a == b


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--root")
    args = a.parse_args()
    toy()
    for k in m.HOME:
        d = json.loads(Path(f"grid_{k}.json").read_text())
        ref = json.loads(Path(f"online_{k}.json").read_text())
        check(d, k, ref)
        if args.root:
            reproduce(d, g.run(args.root, k))
