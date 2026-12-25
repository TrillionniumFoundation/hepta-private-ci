"""Report tradeoffs by speaker rather than relying on merged accuracy."""

import json
from pathlib import Path
from statistics import fmean, median


def report(d):
    rows = d["records"]
    prior = json.loads(Path("price_write.json").read_text())
    assert d["keys"] == prior["setup"]["sha"] and len(rows) == 27
    for r, p in zip(rows, prior["records"], strict=True):
        assert (r["k"], r["seed"], r["shots"]) == (p["k"], p["seed"], p["shots"])
        assert r["query"] == p["query"] and r["old"] == p["older"]
        for name, a in r["arms"].items():
            if name.startswith("every"):
                t = p["trials"]["160" if name.endswith("_protected") else "0"][
                    "physical16_safe"
                ]
                assert (
                    t["query"] == a["query"]["correct"]
                    and t["older"] == a["old"]["correct"]
                )
            if "100" in name or name.endswith("_protected"):
                assert a["anchor"] < 1e-10
            assert sum(b["correct"] for b in a["old_person"]) == a["old"]["correct"]
            assert 0 <= a["guarantee"] <= a["actual"] + 1e-9 and a["gap"] < 1e-7
    result = {}
    for k in rows[0]["arms"]:
        pairs = [(r, r["arms"][k]) for r in rows]

        def percent(s, f, field):
            return 100 * sum(a[f][field] for r, a in s) / sum(a[f]["n"] for r, a in s)

        def By(dev):
            return [
                percent(
                    [
                        (r, a)
                        for r, a in pairs
                        if (r["k"] == 11) == dev and r["shots"] == n
                    ],
                    "query",
                    "correct",
                )
                for n in (1, 3, 5)
            ]

        diff = [
            100 * (a["old"]["correct"] - r["old"]) / a["old"]["n"] for r, a in pairs
        ]
        person = [
            100 * (b["correct"] - p) / b["n"]
            for r, a in pairs
            for b, p in zip(a["old_person"], r["old_person"], strict=True)
        ]
        result[k] = dict(
            official=By(False),
            development=By(True),
            old_worst=min(diff),
            old_drops=sum(x < 0 for x in diff),
            person_worst=min(person),
            person_drops=sum(x < 0 for x in person),
            subjects=len(person),
            max_drift=max(a["anchor"] for r, a in pairs),
            accept=percent(pairs, "query", "active"),
            false_accept=percent(pairs, "old", "active"),
            support=fmean(a["support"] for r, a in pairs),
            fit_ms=median(a["training"] for r, a in pairs) * 1000,
            zero=sum(a["guarantee"] == 0 for r, a in pairs),
        )
    return result


if __name__ == "__main__":
    print(
        json.dumps(
            report(json.loads(Path("scope_audio.json").read_text())),
            indent=1,
            allow_nan=False,
        )
    )
