"""Check support-by-support transfer under four encodings without picking a winner by query."""

from pathlib import Path
import json
from statistics import fmean


def report(base, new):
    incoming = new["setup"]
    earlier = base["setup"]
    assert incoming["old"] == earlier["old"] and incoming["sha"] == earlier["sha"]
    ref = incoming["validation"]
    assert all(v["n"] == v["covered"] for v in ref["grid"].values())
    assert ref["rejected"] == 5 and sum(ref["edges"].values()) == 13824
    for r, v in zip(base["records"], new["records"], strict=True):
        assert all(
            r[k] == v[k]
            for k in [
                "seed",
                "k",
                "support",
                "query",
                "older",
                "shots",
                "query_n",
                "older_n",
                "cost0",
            ]
        )
        for n in ("0", "160"):
            for j in ("query", "older", "worst", "update", "actual"):
                assert r["trials"][n]["ideal"][j] == v["trials"][n]["ideal"][j]
    result = {}
    comparisons = []
    assert len(new["records"]) == len(base["records"]) == 27
    for prefix, source in [
        ("physical", base),
        ("independent", new),
        ("conditional", new),
        ("direct", base),
    ]:
        for bits in (12, 16, 20):
            name = prefix + str(bits)
            config = source["setup"]["transmission"][name]
            stats = {}
            for guard in ("0", "160"):
                points = [
                    (r, r["trials"][guard][name + "_safe"]) for r in source["records"]
                ]
                for r, p in points:
                    mid = r["trials"][guard][name + "_mid"]
                    assert (
                        0 <= p["worst"] <= p["actual"] + 1.0e-9
                        and p["worst"] >= mid["worst"] - 1e-8
                        and p["gap"] < 1e-7
                    )
                    if guard == "160":
                        assert p["anchor"] < 1.0e-10
                    if source is new:
                        comparisons.append(p)

                def group(k):
                    chosen = [
                        (r, t) for r, t in points if r["k"] != 11 and r["shots"] == k
                    ]
                    assert len(chosen) == 6
                    return dict(
                        shots=k,
                        accuracy=100
                        * sum(t["query"] for r, t in chosen)
                        / sum(r["query_n"] for r, t in chosen),
                        mean_gain=fmean(t["worst"] for r, t in chosen),
                        iterations=max(t["steps"] for r, t in chosen),
                    )

                stats[guard] = dict(
                    by_shots=list(map(group, [1, 3, 5])),
                    min_gain=min(p["worst"] for r, p in points),
                    total_change_vs_full_precision=sum(
                        abs(p["query"] - r["trials"][guard]["ideal"]["query"])
                        for r, p in points
                    ),
                )
            result[name] = dict(data=config, results=stats)
    return dict(
        rows=len(comparisons),
        worst_gap=max(p["gap"] for p in comparisons),
        min_gain=min(p["worst"] for p in comparisons),
        max_steps=max(p["steps"] for p in comparisons),
        report=result,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            report(
                *[
                    json.loads(Path(k + ".json").read_text())
                    for k in ("price_write", "price_scale")
                ]
            ),
            allow_nan=False,
            indent=1,
        )
    )
