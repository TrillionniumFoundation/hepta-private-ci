"""Recompute the adaptive expansion depths and count all margins and timings."""

from statistics import median
import json
from relation_results import read, check


def run():
    d = read("top_results.json")
    check(d["fixed"]["sources"])
    cases = read("relation_ids.json")
    rows = d["rows"]
    assert [r["id"] for r in rows] == [r[0] for r in cases["dev"] + cases["test"]]
    assert all(sum(r["done"]) == 16 and r["error"] < 1e-10 for r in rows)
    levels = max(len(r["done"]) for r in rows)
    done = [sum((r["done"] + [0] * levels)[k] for r in rows) for k in range(levels)]
    keys = d["fixed"]["order"]
    total = {}
    for t in ("cpu", "wall"):

        def value(row, arm):
            return row["clock"][arm][t]

        total[t] = {
            k: dict(
                seconds=sum(value(r, k) for r in rows),
                median=median(value(r, k) for r in rows),
                relative=median(value(r, "bounded") / value(r, k) for r in rows),
                wins=sum(value(r, k) < value(r, "bounded") for r in rows),
            )
            for k in keys
        }
    return dict(
        levels=done,
        maximum=max(r["error"] for r in rows),
        stress=d["fixed"]["tests"],
        times=total,
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=1, allow_nan=False))
