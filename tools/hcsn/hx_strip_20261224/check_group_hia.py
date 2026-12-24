"""Recompute aggregate transfer and precision results. Optionally run the two HIA objects."""

import argparse
from pathlib import Path
import json
from statistics import median
import numpy as np
from group_hia import OBJECT, BLOCK, build, stress, length


def read(name):
    return json.loads(Path(name + ".json").read_bytes())


def verify():
    levels = {8: [], 12: [], 16: []}
    first = []
    for t in ("A", "V"):
        g = read("group_" + t)
        p = read("planes_" + t)
        assert g["task"] == p["task"] == t and g["refs"] == read("script_" + t)["refs"]
        assert g["rejected"] == 8 and g["object"] == OBJECT and p["objects"] == [OBJECT, BLOCK]
        assert len(g["rows"]) == 16
        baseline = {(v["method"], v["seed"]): v for v in read("single_" + t)}
        keys = set()
        for a, b in zip(g["rows"], p["rows"], strict=True):
            key = (a["method"], a["seed"])
            assert key == (b["method"], b["seed"]) and key not in keys
            keys.add(key)
            src = baseline[key]
            d = a["width"]
            e = 32 if t == "A" else 36
            assert d == src["width"] and a["weights"] == d * e and len(a["grid"]) == d + e
            assert a["werr"] < 1e-9 and min(a[k] for k in ("quant", "extract", "solve")) > 0
            z = a["timing"]
            u, v, r, w = z["digests"]
            assert u == r == w and u != v and z["payload"] == length(d, e) * 4
            assert min(z[k] for k in ("shards", "merge", "remove", "revive")) > 0
            assert len(a["report"]) == 6
            for j, row in enumerate(a["report"]):
                assert row["method"] == ("shared", "shared_cos")[j % 2]
                assert row["base"] == src["scores"][j // 2][row["method"]]
                assert row["rows"] == (684, 222, 405)[j // 2]
                x, y, q, y2 = row["hashes"]
                assert y == y2 and x != y and q != y
                assert row["maximum"] < 1e-8 and 0 <= row["changed"] <= row["rows"]
                assert 0 <= row["removed"] <= row["rows"]
                first.append(row)
            for bits, case in zip(levels, b["levels"], strict=True):
                factor = 1 if bits == 8 else 2
                assert case["bits"] == bits and case["count"] == 4 * length(factor * d, factor * e)
                assert case["weight_error"] < 1e-9 and len(bytes.fromhex(case["record"])) == 32
                assert set(case["times"]) == {"old", "block", "C"}
                assert all(len(tt) == 3 and min(tt) > 0 for tt in case["times"].values())
                if bits == 8:
                    assert case["record"] == u
                for m, before in zip(case["report"], a["report"], strict=True):
                    assert m["replay"] < 1e-8 and len(m["scores"]) == 27
                    assert 0 <= m["changed"] <= before["rows"] - m["safe"] <= before["rows"]
                    if m["changed"]:
                        assert 0 <= m["max_gap"] <= 2 * m["max_error"]
                    else:
                        assert m["max_gap"] is None
                    if bits == 8:
                        assert (
                            m["scores"] == before["quantized"]
                            and m["digest"] == before["hashes"][1]
                        )
                        assert m["changed"] == before["changed"]
                levels[bits].append(case)
        for key in ("hcsn", "write", "wide12", "frame"):
            rows = [v for v in g["rows"] if v["method"] == key]
            assert len(rows) == (1 if key == "frame" else 5)
            acc = np.mean(
                [
                    [
                        [np.mean(s[k]) for k in ("base", "quantized", "fewer")]
                        for s in v["report"][1::2]
                    ]
                    for v in rows
                ],
                0,
            )
            print(t, key, "base, rounded, removed", np.round(100 * acc, 3).tolist())
    assert sum(v["rows"] for v in first) == 83904
    print(
        "row choices, changes, removed",
        *[sum(v[k] for v in first) for k in ("rows", "changed", "removed")]
    )
    for bits, all_cases in levels.items():
        summary = [v for case in all_cases for v in case["report"]]
        ratios = [median(c["times"]["old"]) / median(c["times"]["block"]) for c in all_cases]
        print(
            bits,
            "changes",
            sum(v["changed"] for v in summary),
            "guarded",
            sum(v["safe"] for v in summary),
            "minimum/median/maximum bytes",
            min(c["count"] for c in all_cases),
            median(c["count"] for c in all_cases),
            max(c["count"] for c in all_cases),
            "old/block/C ms",
            *[
                round(1000 * median(median(c["times"][k]) for c in all_cases), 3)
                for k in ("old", "block", "C")
            ],
            "paired ratio",
            round(median(ratios), 3),
            "max score residual",
            max(v["replay"] for v in summary)
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--objects", type=Path, nargs=2)
    args = p.parse_args()
    verify()
    if args.objects:
        for path, fast in zip(args.objects, (False, True), strict=True):
            assert stress(build(path, block=fast)) == 8
        print("HIA native stress OK")
