"""Paired checks for every support, including all reported hold-out directions."""

import json
from pathlib import Path
from statistics import fmean, median


def summary(d):
    records = d["records"]
    assert len(records) == 27 and len({r["support"] for r in records}) == 27
    assert d["rank"] == 160 and sum(r["shots"] * 20 for r in records) == d["setup"]["n"]
    controls = {
        f: json.loads(Path("enroll_" + f + ".json").read_text())
        for f in ("development", "official")
    }
    src = {
        (p["speaker"], r["seed"], r["shots"]): r
        for v in controls.values()
        for p in v["speakers"]
        for r in p["records"]
    }
    ge = []
    variants = list(d["setup"]["transmission"])
    for r in records:
        o = src[r["k"], r["seed"], r["shots"]]
        assert r["support"] == o["support"] and r["query_n"] == o["n"]
        assert r["query"] == o["hits"]["hybrid"][0]
        assert set(r["trials"]) == {"0", "160"}
        for number, t in r["trials"].items():
            assert len(t) == 14
            for k in variants:
                a, b = t[k + "_mid"], t[k + "_safe"]
                assert (
                    0 <= b["worst"] <= b["actual"] + 1e-10
                    and b["worst"] >= a["worst"] - 1e-7
                )
                assert (
                    abs(b["gap"] - b["dual_gap"]) < 1e-9
                    and abs(b["upper"] - a["upper"]) < 1e-12
                )
                assert b["actual"] <= t["ideal"]["actual"] + 1e-8
                if number == "160":
                    assert max(a["anchor"], b["anchor"]) < 1e-10
                ge.append((r, int(number), a, b))
    out = dict(
        total=len(ge),
        skips=sum(t["rejected"] for _, _, _, t in ge),
        max_steps=max(t["steps"] for _, _, _, t in ge),
        max_gap=max(t["gap"] for _, _, _, t in ge),
        min_improvement=min(t["worst"] for _, _, _, t in ge),
        max_anchor=max(t["anchor"] for _, n, _, t in ge if n == 160),
        max_free_anchor=max(t["anchor"] for _, n, _, t in ge if n == 0),
        teacher_seconds=sum(r["teacher"] for r in records),
        profile={},
    )
    for a in ("0", "160"):
        report = {}
        for k in (
            "physical12_mid",
            "physical12_safe",
            "physical16_safe",
            "physical20_safe",
            "direct12_safe",
            "ideal",
        ):
            s = [(r, r["trials"][a][k]) for r in records]

            def group(rows):
                return [
                    round(
                        100
                        * sum(r[c] for _, r in rows)
                        / sum(p["query_n"] for p, _ in rows),
                        6,
                    )
                    for c in ("query",)
                ]

            diff = [100 * (v["older"] - r["older"]) / r["older_n"] for r, v in s]
            by_shots = []
            for n in (1, 3, 5):
                batch = [(r, v) for r, v in s if r["shots"] == n]
                user = [(r, v) for r, v in batch if r["k"] != 11]
                dev = [(r, v) for r, v in batch if r["k"] == 11]
                by_shots.append(
                    dict(
                        shots=n,
                        dev=group(dev)[0],
                        official=group(user)[0],
                        mean_guarantee=fmean(v["worst"] for r, v in user),
                        mean_observed=fmean(v["actual"] for r, v in user),
                        median_ms=1000
                        * median(
                            v["seconds"] + r["trials"][a]["factor"] for r, v in batch
                        ),
                    )
                )
            report[k] = dict(
                min_diff=min(diff),
                mean_diff=fmean(diff),
                worse=sum(z < 0 for z in diff),
                panels=by_shots,
            )
        out["profile"][a] = report
    return out


if __name__ == "__main__":
    print(
        json.dumps(
            summary(json.loads(Path("price_write.json").read_text())),
            indent=1,
            allow_nan=False,
        )
    )
