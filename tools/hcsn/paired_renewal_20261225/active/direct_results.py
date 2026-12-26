"""Recompute the label-only assignment, same architecture BP, and time to validation quality."""

from pathlib import Path
from statistics import median, mean
import json, sys
import numpy as np
from relation_results import check, read
from soft_record import decode


def run(file):
    d = read(file)
    check(d["fixed"]["sources"])
    seeds = d["fixed"]["seeds"]
    meta = read("shd_rev_index.json")
    y, p = (decode(meta[k]) for k in ("labels", "people"))
    hold = (p == 4) | (p == 5)
    assert len(y) == 2264 and int(hold.sum()) == 1840
    references = [v for v in d["rows"] if v["arm"] == "bp"]
    assert all(t["original_same"] for t in references) and len(references) == 3
    record = {}
    main = [r for r in d["rows"] if r["arm"] == "full"]
    assert len(main) == 3 and all(r["stored"] == main[0]["stored"] for r in main)
    for key in d["fixed"]["arms"]:
        rows = [v for v in d["rows"] if v["arm"] == key]
        assert [v["seed"] for v in rows] == seeds
        result = []
        for q, t in zip(rows, references, strict=True):
            pred = decode(q["test"]["prediction"])
            assert int((pred == y).sum()) == q["test"]["hits"]
            hit = pred == y
            original = decode(t["test"]["prediction"]) == y
            if key == "bp":
                valid = max(z["valid"]["hits"] for z in q["trace"])
                fit = [
                    sum(z["time"]["fit"][k] for z in q["trace"])
                    for k in ("cpu", "wall")
                ]
            else:
                valid = q["valid"]["hits"]
                fit = [q["clock"]["fit"][k] for k in ("cpu", "wall")]
                assert q["wire"].get("max_error", 0) < 1e-8
            result.append(
                [
                    valid,
                    int(hit.sum()),
                    int(hit[hold].sum()),
                    int((hit & ~original & hold).sum()),
                    int((~hit & original & hold).sum()),
                    *fit,
                    q["clock"]["test"]["cpu"],
                ]
            )
        record[key] = dict(
            raw=result,
            mean_percent=[
                100 * mean(q[j] for q in result) / n
                for j, n in enumerate([998, 2264, 1840])
            ],
            median=[median(v[j] for v in result) for j in [5, 6, 7]],
        )
    budget = []
    for run, primary, item in zip(references, main, record["full"]["raw"], strict=True):
        index = next(
            (
                j
                for j, q in enumerate(run["trace"])
                if q["valid"]["hits"] >= primary["valid"]["hits"]
            ),
            None,
        )
        budget.append(
            None
            if index is None
            else dict(
                steps=run["trace"][index]["steps"],
                cpu=sum(q["time"]["fit"]["cpu"] for q in run["trace"][: index + 1]),
                ratio=sum(q["time"]["fit"]["cpu"] for q in run["trace"][: index + 1])
                / item[5],
            )
        )
    return dict(
        labels=[
            "valid",
            "official",
            "held",
            "only_fit_held",
            "only_bp_held",
            "cpu",
            "wall",
            "test_cpu",
        ],
        reference=d["fixed"]["reference"],
        parameters=main[0]["stored"]["parameters"],
        main_error=max(t["wire"]["max_error"] for t in main),
        local=main[0]["report"],
        first_same_validation=budget,
        arms=record,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(Path(sys.argv[1] if len(sys.argv) > 1 else "direct_trial.json")),
            allow_nan=False,
            indent=1,
        )
    )
