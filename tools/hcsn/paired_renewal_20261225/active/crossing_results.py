"""Verify the 21 threshold-crossing experiments using paired counts and stored choices."""

from pathlib import Path
from statistics import median
import json, sys
import numpy as np
from soft_record import decode
from relation_results import read, check

NAMES = ["cold", "warm", "original", "empty", "lowpass", "sigmoid", "lif"]


def run(folder=Path(".")):
    meta = read("shd_rev_index.json")
    check(meta["sources"])
    y, p = (decode(meta[k]) for k in ("labels", "people"))
    hold = np.isin(p, [4, 5])
    assert len(y) == 2264 and hold.sum() == 1840
    rows = {m: [] for m in NAMES}
    wire = []
    for j, seed in enumerate(meta["seeds"]):
        old = read(f"counts_{seed}.json")["rows"][0]
        for k in NAMES:
            d = read(folder / f"crossing_{seed}_{k}.json")
            check(d["fixed"]["sources"])
            assert (
                d["fixed"]["seed"] == seed
                and d["fixed"]["order"] == NAMES[2 * j :] + NAMES[: 2 * j]
            )
            r = d["row"]
            assert r["arm"] == k and r["seed"] == seed
            assert r["order"] == old["order"] and r["init"] == old["init"]
            assert r["parameters"] == 8552 and len(r["weights"]) == 4
            steps = r["trace"]
            assert [t["steps"] for t in steps] == list(range(20, 241, 20))
            assert all(
                len(t["loss"]) == 20 and np.isfinite(t["loss"]).all() for t in steps
            )
            top = max(steps, key=lambda t: t["valid"]["hits"])
            assert top["steps"] == r["selected"]
            hits = top["valid"]["hits"]
            first = next(
                (t["steps"] for t in steps if t["valid"]["hits"] >= 0.8 * 998), None
            )
            test = r["test"]
            v = decode(test["prediction"])
            assert v.shape == y.shape and v.min() >= 0 and v.max() < 20
            ok = v == y
            assert ok.sum() == test["hits"] and (ok & hold).sum() == test["held"]
            if k == "cold":
                ref = ok
                wire.append(max(r["wire"]))
                assert wire[-1] < 1.0e-6
            cover = r["coverage"]
            assert cover["n"] == len(y) * 192 == cover["silent"] + cover["active"]
            if k not in ("sigmoid", "lif"):
                assert cover["would_rest"] == cover["silent"]

            def compare(mask):
                return [
                    int((ok & mask).sum()),
                    int((ref & ~ok & mask).sum()),
                    int((ok & ~ref & mask).sum()),
                ]

            times = [
                sum(t["clock"]["fit"][key] for t in steps) for key in ("cpu", "wall")
            ]
            rows[k].append(
                dict(
                    seed=seed,
                    steps=r["selected"],
                    valid=hits,
                    first80=first,
                    all=compare(p >= 0),
                    four=compare(p == 4),
                    five=compare(p == 5),
                    held=compare(hold),
                    clock=times,
                    coverage=cover,
                )
            )
    summary = {}
    for k, items in rows.items():
        freq = {}
        for label in (
            "silent",
            "active_cross",
            "distance_nonpositive",
            "distance_cross",
            "local",
        ):
            n = 2264 * 12 * (15 if label.endswith("cross") else 16)
            freq[label] = 100 * sum(r["coverage"][label] for r in items) / (3 * n)

        def rate(key, n):
            total = np.sum([r[key] for r in items], axis=0).tolist()
            return [100 * total[0] / (3 * n), *total[1:]]

        summary[k] = dict(
            percent=100 * sum(r["valid"] for r in items) / (3 * 998),
            all=rate("all", 2264),
            held=rate("held", 1840),
            coverage=freq,
            cpu=median(r["clock"][0] for r in items),
            wall=median(r["clock"][1] for r in items),
            passed=sum(r["first80"] is not None for r in items),
        )
    return dict(rows=rows, summary=summary, wire=wire)


if __name__ == "__main__":
    print(
        json.dumps(
            run(Path(sys.argv[1] if len(sys.argv) > 1 else ".")),
            allow_nan=False,
            separators=(",", ":"),
        )
    )
