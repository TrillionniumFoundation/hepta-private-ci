"""Recompute every paired speech comparison, stopping test and cost from saved fits."""

from statistics import median
import json
import numpy as np
from soft_record import decode
from relation_results import read, check

BODIES = [
    "pca_reachable",
    "pca_off",
    "between_reachable",
    "weighted_reachable",
    "bp_trained",
]
METHODS = ["ridge", "adamw", "adam", "plain", "accelerated"]


def trace(r, method):
    t = r["trace"]
    if method not in METHODS[3:]:
        assert t == {}
        return 0
    a = decode(t["history"])
    n = t["steps"]
    assert a.shape == (n, 5) and n % 8 == 0 and 8 <= n <= 192 and np.isfinite(a).all()
    assert (np.diff(a[:, 0]) <= 1e-12).all() and (a[:, 1:] >= 0).all()
    assert (np.diff(a[:, 2:4], axis=0) >= 0).all()
    assert np.all(np.isin(a[:, 4], [0, 1])) and a[:, 4].sum() == t["restarts"]
    assert 0 <= t["excess"] < 1e-10 and 0 <= t["beta"] < 1 and t["kappa"] >= 1
    assert (t["beta"] > 0) == (method == "accelerated")
    assert abs(a[-1, 0] - r["objective"]) < 1e-10 and abs(a[-1, 1] - r["bound"]) < 1e-10
    assert (a[7:-1:8, 1] > 1e-6).all() and (n == 192 or r["bound"] <= 1e-6)
    assert t["converged"] == (r["bound"] <= 1e-6)
    return n


def run():
    meta = read("shd_rev_index.json")
    y, p = (decode(meta[k]) for k in ("labels", "people"))
    held = np.isin(p, [4, 5])
    assert y.shape == p.shape == (2264,) and held.sum() == 1840
    details = {}
    small = []
    for seed in meta["seeds"]:
        old = read(f"repair_{seed}.json")
        for body in BODIES:
            f = read(f"ce_{seed}_{body}.json")
            spec = f["fixed"]
            check(spec["sources"])
            assert spec["seed"] == seed and f["body"] == body
            assert (
                spec["bodies"] == BODIES
                and spec["methods"] == METHODS
                and set(f["results"]) == set(METHODS)
            )
            if "independent" in f:
                small.append(f["independent"])
                for test in small[-1]:
                    assert test["gradient"] < 1e-10
                    for e, b, n in test["solutions"]:
                        assert -1e-10 <= e <= b + 1e-10 and b <= 1e-6
            d = f["design"]
            axis, kind = body.split("_")
            prior = old["rows"][axis]
            assert d["encoder"] == prior["details"]["encoder"]
            z = details.setdefault(body, {})
            best = min(r["objective"] for r in f["results"].values())
            for m in METHODS:
                r = f["results"][m]
                if m in METHODS[:2]:
                    control = prior["panel"][kind]["choices"][
                        "ridge" if m == "ridge" else "head_bp"
                    ]
                    assert all(r[k] == control[k] for k in ("valid", "test"))
                test = r["test"]
                pred = decode(test["prediction"])
                assert pred.shape == y.shape and pred.min() >= 0 and pred.max() < 20
                assert (y == pred).sum() == test["hits"] and (
                    y[held] == pred[held]
                ).sum() == test["held"]
                v = r["valid"]
                assert v["n"] == len(decode(v["prediction"])) == 998
                assert 0 <= r["objective"] - best <= r["bound"] + 1e-10
                n = trace(r, m)
                head = r["clock"]["head"]
                t = d["clock"]
                z.setdefault(m, []).append(
                    [
                        seed,
                        v["hits"],
                        test["hits"],
                        test["held"],
                        r["objective"],
                        r["bound"],
                        n,
                        head["cpu"],
                        head["wall"],
                        head["cpu"] + t["fit"]["cpu"] + t["mix_fit"]["cpu"],
                        head["wall"] + t["fit"]["wall"] + t["mix_fit"]["wall"],
                    ]
                )
    assert len(small) == 3 and small[0] == small[1] == small[2]
    summary = {}
    for body, results in details.items():
        summary[body] = {}
        for m, rows in results.items():
            a = np.array(rows)
            assert len(rows) == 3 and np.isfinite(a).all()
            summary[body][m] = dict(
                percent=(100 * a[:, 1:4].mean(axis=0) / [998, 2264, 1840]).tolist(),
                objective=median(a[:, 4]),
                max_bound=float(a[:, 5].max()),
                pass_count=int((a[:, 5] <= 1e-6).sum()),
                max_steps=int(a[:, 6].max()),
                times=np.median(a[:, 7:], axis=0).tolist(),
            )
    return dict(
        fields="seed valid all held objective upper_bound iterations head_cpu head_wall fit_cpu fit_wall".split(),
        independent=small[0],
        summary=summary,
        details=details,
    )


if __name__ == "__main__":
    print(json.dumps(run(), separators=(",", ":"), allow_nan=False))
