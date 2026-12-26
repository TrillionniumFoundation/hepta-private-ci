"""Recover held-speaker results by input preparation, pair assignment and readout."""

from pathlib import Path
from statistics import median
import json, sys
import numpy as np
from relation_results import read, check
from soft_record import decode


def run(folder):
    meta = read("shd_rev_index.json")
    y, p = (decode(meta[k]) for k in ("labels", "people"))
    m = (p == 4) | (p == 5)
    rows = {}
    extra = {}
    for seed in meta["seeds"]:
        d = read(folder / f"repair_{seed}.json")
        check(d["fixed"]["sources"])
        assert d["fixed"]["seed"] == seed and len(d["rows"]) == 6
        ref = read(f"shd_rev_{seed}_physical.json")
        direct = read("direct_trial.json")
        for axis, info in d["rows"].items():
            stage = info["details"]
            proof = stage["proof"]
            if axis == "bp":
                assert proof["same"] and proof["hits"] == ref["test"]["hits"]
            if axis in ("weighted", "unweighted"):
                assert proof["svd_error"] < 1e-10
            assert len(info["panel"]) == (4 if axis == "bp" else 3)
            for kind, item in info["panel"].items():
                state = item["report"]
                if kind in ("reachable", "clip"):
                    assert len(state) == 4 and all(
                        g["kkt"] < 1e-9 and g["post"] <= g["pre"] + 1e-10 for g in state
                    )
                if axis == "weighted" and kind == "reachable":
                    extra[seed] = dict(projection=proof, layer=state)
                for readout, r in item["choices"].items():
                    held = decode(r["test"]["prediction"])
                    assert (
                        held.shape == y.shape
                        and held.max() < 20
                        and int(((held == y) & m).sum()) == r["test"]["held"]
                        and int((held == y).sum()) == r["test"]["hits"]
                    )
                    if readout == "whole_bp":
                        assert ref["test"]["prediction"] == r["test"]["prediction"]
                    if axis == "between" and kind == "clip" and readout == "ridge":
                        g = next(
                            v
                            for v in direct["rows"]
                            if v["seed"] == seed and v["arm"] == "full"
                        )
                        assert np.array_equal(held, decode(g["test"]["prediction"]))
                    val = r["valid"]
                    assert len(decode(val["prediction"])) == val["n"] == 998
                    cpu = (
                        stage["clock"]["fit"]["cpu"]
                        + item["clock"]["mix"]["cpu"]
                        + item["clock"][readout]["cpu"]
                    )
                    rows.setdefault(axis + "_" + kind + "_" + readout, []).append(
                        [seed, val["hits"], r["test"]["hits"], r["test"]["held"], cpu]
                    )
    assert len(rows) == 39 and all(len(x) == 3 for x in rows.values())
    summary = {}
    for field, q in rows.items():
        x = np.array(q)
        summary[field] = [
            (100 * x[:, 1:4].mean(0) / [998, 2264, 1840]).tolist(),
            median(z[-1] for z in q),
        ]
    return dict(
        fields=["seed", "valid", "test", "held", "cpu"],
        main="weighted_reachable_ridge",
        main_check=extra,
        summary=summary,
        rows=rows,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(Path(sys.argv[1] if len(sys.argv) > 1 else ".")),
            separators=(",", ":"),
            allow_nan=False,
        )
    )
