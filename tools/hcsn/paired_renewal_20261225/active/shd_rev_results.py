"""Stratified recount of reversible SHD encoders and direct paired disagreements."""

import json, sys
from pathlib import Path
from statistics import mean, median
import numpy as np
from soft_record import decode
from relation_results import read, check


def run(folder):
    meta = read(folder / "shd_rev_index.json")
    check(meta["sources"])
    answers, people = map(lambda key: decode(meta[key]), ("labels", "people"))
    assert len(answers) == len(people) == 2264 and answers.max() < 20
    held = (people == 4) | (people == 5)
    assert held.sum() == 1840
    splits = {
        "official": np.ones_like(held),
        "held": held,
        "other": ~held,
        "four": people == 4,
        "five": people == 5,
    }
    labels = meta["model"]
    seeds = meta["seeds"]
    out = {k: [] for k in labels}
    errors = []
    for seed in seeds:
        rows = {k: read(folder / f"shd_rev_{seed}_{k}.json") for k in labels}
        assert all(len({r[k] for r in rows.values()}) == 1 for k in ("order", "init"))
        assert len({r["mixer"] for r in rows.values() if r["mixer"] is not None}) == 1
        ref = rows["physical"]
        checkup = ref["verification"]
        errors.append(
            [
                checkup["recovered"],
                max(checkup["errors"]["physical"]),
                max(checkup["errors"]["wire"]),
            ]
        )
        assert max(errors[-1]) < 1e-7
        p = decode(ref["test"]["prediction"])
        for arm, row in rows.items():
            assert (row["seed"], row["arm"]) == (seed, arm)
            h = row["trace"]
            assert [q["steps"] for q in h] == list(range(20, 241, 20))
            assert all(
                q["valid"]["n"] == 998
                and len(q["fit"]) == 20
                and np.isfinite(q["fit"]).all()
                for q in h
            )
            best = max(h, key=lambda item: item["valid"]["hits"])
            assert best["steps"] == row["selected"]
            pred = decode(row["test"]["prediction"])
            assert pred.shape == (2264,) and pred.max() < 20

            def stats(mask):
                a, b = (p == answers) & mask, (pred == answers) & mask
                return [
                    int(mask.sum()),
                    int(b.sum()),
                    int((a & ~b).sum()),
                    int((b & ~a).sum()),
                    int(((p != pred) & mask).sum()),
                ]

            counted = {k: stats(t) for k, t in splits.items()}
            assert (
                counted["official"][1] == row["test"]["hits"]
                and counted["held"][1] == row["test"]["held"]
            )
            first = next(
                (q["steps"] for q in h if q["valid"]["hits"] >= 0.8 * 998), None
            )
            out[arm].append(
                dict(
                    seed=seed,
                    first80=first,
                    parameters=row["parameters"],
                    effective=row["effective"],
                    selected=row["selected"],
                    valid=best["valid"]["hits"],
                    fit=[sum(s["time"]["fit"][k] for s in h) for k in ("cpu", "wall")],
                    evaluation=[row["clock"]["test"][k] for k in ("cpu", "wall")],
                    stats=counted,
                )
            )
    summary = {}
    for arm, rows in out.items():

        def combine(k):
            values = [r["stats"][k] for r in rows]
            n, h, a, b, d = map(int, np.sum(values, axis=0))
            return dict(
                hits=[q[1] for q in values],
                mean_pct=100 * h / n,
                only_reversible=a,
                only_current=b,
                different=d,
            )

        summary[arm] = dict(
            counts={k: combine(k) for k in splits},
            fit_cpu=median(r["fit"][0] for r in rows),
            fit_wall=median(r["fit"][1] for r in rows),
            valid=100 * mean(r["valid"] for r in rows) / 998,
            first80=[r["first80"] for r in rows],
        )
    return dict(
        fields=["n", "hits", "only_reversible", "only_current", "different"],
        errors=errors,
        summary=summary,
        trials=out,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(Path(sys.argv[1] if len(sys.argv) > 1 else ".")),
            separators=(",", ":"),
            allow_nan=False,
        )
    )
