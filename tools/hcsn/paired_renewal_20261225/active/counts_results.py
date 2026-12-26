"""Retain all repeat decisions for stochastic-clock, deterministic and calibrated controls."""

from pathlib import Path
from statistics import mean, median
import json, sys
import numpy as np
from relation_results import check, read
from soft_record import decode


def run(folder):
    meta = read("shd_rev_index.json")
    check(meta["sources"])
    y, person = [decode(meta[k]) for k in ("labels", "people")]
    held = (person == 4) | (person == 5)
    assert held.sum() == 1840 and len(y) == 2264
    reports = {}
    parity = []
    for seed in meta["seeds"]:
        d = read(folder / f"counts_{seed}.json")
        check(d["fixed"]["sources"])
        r = {a["arm"]: a for a in d["rows"]}
        assert set(r) == set(d["fixed"]["arms"]) and len(r) == len(d["rows"]) == 7
        assert {q["seed"] for q in r.values()} == {seed}
        assert len(set(a["init"] for a in r.values())) == 1
        prev = read(f"shd_rev_{seed}_physical.json")
        assert all(a["order"] == prev["order"] for a in r.values())
        ref = decode(r["ages"]["test"]["prediction"])
        parity.append(max(r["ages"]["wire"]))
        assert parity[-1] < 1e-6
        for arm, row in r.items():
            trace = row["trace"]
            assert [q["steps"] for q in trace] == list(range(20, 241, 20))
            assert all(
                len(a["fit"]) == 20 and np.isfinite(a["fit"]).all() for a in trace
            )
            best = max(trace, key=lambda a: a["valid"]["hits"])
            assert best["steps"] == row["selected"]
            hit = decode(row["test"]["prediction"])
            assert hit.shape == y.shape and hit.max() < 20
            assert (
                int((hit == y).sum()) == row["test"]["hits"]
                and int(((hit == y) & held).sum()) == row["test"]["held"]
            )

            def compare(m):
                p = (ref == y) & m
                q = (hit == y) & m
                return [
                    int(q.sum()),
                    int((p & ~q).sum()),
                    int((q & ~p).sum()),
                    int(((hit != ref) & m).sum()),
                ]

            first = next(
                (i for i, t in enumerate(trace) if t["valid"]["hits"] >= 0.8 * 998),
                None,
            )
            reports.setdefault(arm, []).append(
                dict(
                    seed=seed,
                    parameters=row["parameters"],
                    active=row["active"],
                    valid=best["valid"]["hits"],
                    selected=row["selected"],
                    first80=None
                    if first is None
                    else [
                        trace[first]["steps"],
                        sum(t["time"]["fit"]["cpu"] for t in trace[: first + 1]),
                    ],
                    fit=[
                        sum(t["time"]["fit"][k] for t in trace) for k in ("cpu", "wall")
                    ],
                    test=row["clock"]["test"]["cpu"],
                    all=compare(np.ones_like(held)),
                    held=compare(held),
                    four=compare(person == 4),
                    five=compare(person == 5),
                )
            )
    summary = {}
    for key, rows in reports.items():

        def scores(k, n):
            h, a, b, c = map(int, np.sum([q[k] for q in rows], 0))
            return [100 * h / (n * len(rows)), a, b, c]

        summary[key] = dict(
            valid=100 * mean(q["valid"] for q in rows) / 998,
            all=scores("all", 2264),
            held=scores("held", 1840),
            cpu=median(q["fit"][0] for q in rows),
            wall=median(q["fit"][1] for q in rows),
            test=median(q["test"] for q in rows),
        )
    return dict(
        fields=["hits_or_percent", "only_ages", "only_current", "different"],
        wire=parity,
        summary=summary,
        records=reports,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(Path(sys.argv[1] if len(sys.argv) > 1 else ".")),
            separators=(",", ":"),
            allow_nan=False,
        )
    )
