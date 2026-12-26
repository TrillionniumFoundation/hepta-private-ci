"""Verify the optimizer's recorded descent, certificates, timings and paired predictions."""

import json
from pathlib import Path
from statistics import median
import numpy as np
from soft_record import decode
from relation_results import read, check
from ce_results import BODIES

METHODS = ["momentum", "identity", "centered"]


def validate(r, name, seed, y, mask, t):
    test = r["test"]
    pred = decode(test["prediction"])
    assert pred.shape == y.shape and pred.min() >= 0 and pred.max() < 20
    assert (y == pred).sum() == test["hits"] and (y[mask] == pred[mask]).sum() == test[
        "held"
    ]
    v = r["valid"]
    assert v["n"] == len(decode(v["prediction"])) == 998
    h = r["trace"]
    x = decode(h["history"])
    n = h["steps"]
    assert x.shape == (n, 9) and n <= 192 and np.isfinite(x).all()
    assert np.all(x >= -1.0e-12) and np.all(np.diff(x[:, 2:4], axis=0) >= 0)
    assert np.all(np.isin(x[:, 4], [0.0, 1.0])) and np.all(np.diff(x[:, 5]) >= 1)
    assert np.abs(np.log(20) - x[:, 7].cumsum() - x[:, 0]).max() < 1.0e-10
    assert np.all(x[:-1, 1] > 1.0e-6) and (n == 192 or x[-1, 1] <= 1.0e-6)
    assert (
        h["converged"] == (x[-1, 1] <= 1.0e-6)
        and x[-1, 1] == h["gap"]
        and h["calls"] == x[-1, 5]
    )
    assert abs(x[-1, 0] - r["objective"]) < 1.0e-11
    if name != "momentum":
        assert (x[:, 7] >= 0.5 * x[:, 8] - 1.0e-12).all()
    clock = r["clock"]["head"]
    return dict(
        seed=seed,
        objective=r["objective"],
        gap=h["gap"],
        steps=n,
        converged=h["converged"],
        calls=h["calls"],
        fallback=int(x[:, 4].sum()),
        valid=v["hits"],
        all=test["hits"],
        held=test["held"],
        cpu=clock["cpu"],
        wall=clock["wall"],
        fit_cpu=t["fit"]["cpu"] + t["mix_fit"]["cpu"] + clock["cpu"],
        fit_wall=t["fit"]["wall"] + t["mix_fit"]["wall"] + clock["wall"],
    )


def run(directory=Path(".")):
    meta = read("shd_rev_index.json")
    y, p = (decode(meta[k]) for k in ("labels", "people"))
    mask = np.isin(p, [4, 5])
    assert mask.sum() == 1840 and len(y) == 2264
    small = []
    pairs = {name: [] for name in METHODS[:2]}
    rows = {}
    for body in BODIES:
        z = rows[body] = {m: [] for m in METHODS}
        for seed in meta["seeds"]:
            a = read(directory / f"curvature_{seed}_{body}.json")
            check(a["fixed"]["sources"])
            assert a["fixed"]["seed"] == seed and a["fixed"]["body"] == body
            original = read(f"ce_{seed}_{body}.json")
            assert all(
                a["design"][k] == original["design"][k]
                for k in ("encoder", "train", "valid", "test")
            )
            if "small" in a:
                small.append(a["small"])
                for ex in small[-1]:
                    assert ex["hvp"] < 1.0e-11
                    for d, b, _ in ex["items"].values():
                        assert -1.0e-10 <= d <= b + 1.0e-10 and b <= 1.0e-6
            best = min(
                r["objective"]
                for r in [*a["results"].values(), *original["results"].values()]
            )
            for name in METHODS:
                r = a["results"][name]
                v = validate(r, name, seed, y, mask, a["design"]["clock"])
                assert v["objective"] - best <= v["gap"] + 1.0e-11
                z[name].append(v)
            for m in pairs:
                main, ref = z["centered"][-1], z[m][-1]
                if main["converged"] and ref["converged"]:
                    pairs[m].append(
                        [
                            ref[k] / main[k]
                            for k in ["cpu", "wall", "fit_cpu", "fit_wall", "calls"]
                        ]
                    )
    assert len(small) == 3 and small[0] == small[1] == small[2]
    summary = {}
    for body, d in rows.items():
        q = summary[body] = {}
        for m, v in d.items():
            q[m] = dict(
                pass_count=sum(t["converged"] for t in v),
                max_gap=max(t["gap"] for t in v),
                fallback=sum(t["fallback"] for t in v),
                steps=[t["steps"] for t in v],
                percent=[
                    100 * sum(t[k] for t in v) / (3 * n)
                    for k, n in zip(["valid", "all", "held"], [998, 2264, 1840])
                ],
                times=[
                    median(t[k] for t in v)
                    for k in ["cpu", "wall", "fit_cpu", "fit_wall"]
                ],
            )
    ratios = {
        m: dict(
            pairs=len(v),
            median=np.median(v, axis=0).tolist(),
            faster=(np.array(v) > 1.0).sum(axis=0).tolist(),
        )
        for m, v in pairs.items()
    }
    return dict(
        ratio_fields="cpu wall fit_cpu fit_wall calls".split(),
        ratios=ratios,
        small=small[0],
        summary=summary,
        rows=rows,
    )


if __name__ == "__main__":
    print(json.dumps(run(), separators=(",", ":"), allow_nan=False))
