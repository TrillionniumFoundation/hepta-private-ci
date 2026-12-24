"""Validate predeclared selection and report test performance of all policies."""

from collections import Counter
import json
from pathlib import Path
from statistics import mean, median

from choose_write import OPTIONS


def review():
    here = Path(__file__).resolve().parent
    rows = [json.loads(s) for s in (here / "selection.jsonl").read_text().splitlines()]
    assert len(rows) == 9 and all(len(r) == 1 for r in rows)
    table = {k: v for r in rows for k, v in r.items()}
    ref = json.loads((here / "flow_write.json").read_text())
    speakers = ["speaker_" + s for s in "george jackson lucas nicolas theo yweweler".split()]
    assert list(table) == ["digits", "motion", "av", *speakers]
    methods = ["keep"] + [k for k, _ in OPTIONS]
    results = []
    for name, p in table.items():
        if name in ref:
            assert p["source"] == ref[name]["source"] and p["samples"] == ref[name]["samples"]
            assert (p["train"], p["valid"]) == {
                "digits": (1144, 203),
                "motion": (6362, 990),
                "av": (1008, 144),
            }[name]
        else:
            assert p["source"] == "a2e8a660492f28d9eed6270b290d26cbc5c81d6077ce87d3c0ad5adf4d4ee696"
            assert (p["train"], p["valid"], p["samples"]) == (2000, 500, {"test": 500})
        assert [r["seed"] for r in p["rows"]] == [11, 37, 83, 127, 211]
        for r in p["rows"]:
            d = r["decision"]
            assert d["validation_size"] == p["valid"] and 0 <= r["maximum"] < 1e-8 and r["cpu"] > 0
            assert list(d["correct"]) == list(r["scores"]) == methods
            assert max(methods, key=d["correct"].get) == d["selected"]
            assert all(0 <= n <= p["valid"] for n in d["correct"].values())
            for q in r["scores"].values():
                assert len(bytes.fromhex(q["pred"])) == 32
                assert q["counts"].keys() == p["samples"].keys()
                assert all(0 <= k <= p["samples"][g] for g, k in q["counts"].items())
        for g, n in p["samples"].items():
            summary = []
            for r in p["rows"]:
                hit = {m: t["counts"][g] for m, t in r["scores"].items()}
                hit["selected"] = hit[r["decision"]["selected"]]
                summary.append(hit)
            results.append((name, g, n, summary))
    for name, g, n, r in results:
        print(
            name,
            g,
            *(round(100 * mean(v[m] for v in r) / n, 3) for m in methods + ["selected"]),
            "vs readout",
            [v["selected"] - v["readout"] for v in r]
        )
    for group in (["digits"], ["motion"], ["av"], speakers):
        allrows = [r for k in group for r in table[k]["rows"]]
        print(
            group[0],
            Counter(r["decision"]["selected"] for r in allrows),
            median(r["cpu"] for r in allrows),
            max(r["maximum"] for r in allrows),
        )
    print(
        "speech",
        *[
            round(mean(100 * v[m] / n for k, g, n, r in results if k in speakers for v in r), 3)
            for m in methods + ["selected"]
        ]
    )


if __name__ == "__main__":
    review()
