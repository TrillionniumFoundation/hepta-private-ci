"""Verify paired sampling, all switch bits and model results without training packages."""

import json
from statistics import mean, median
import hashlib
from relation_results import check, read, remeasure
import base64
import struct
import math
import zlib

ARMS = ("phase", "plain", "lif", "attention", "conv", "sigmoid", "gru")
SEEDS = (3911, 3923, 3947)


def one(row, n):
    raw = zlib.decompress(base64.b64decode(row["raw"], validate=True))
    assert len(raw) == 34 * n * 4
    for scores, a, b in zip(
        struct.iter_unpack("<34f", raw), row["first"], row["second"], strict=True
    ):
        assert (
            all(math.isfinite(x) for x in scores)
            and 0 <= a < 34
            and 0 <= b < 34
            and a != b
        )
        assert [scores[a], scores[b]] == sorted(scores, reverse=True)[:2] and scores[
            a
        ] > scores[b]


def run():
    ids = read("relation_ids.json")
    phys = read("relation_physical.json")
    for m in (phys["sources"],):
        check(m)
    order = ids["dev"] + ids["test"]
    modes = read("learned_routes.json")
    totals = dict(records=0, words=0, queries=0, changed=0, max_error=0.0)
    reference = {}
    for mode in ("full", "half"):
        data = modes[mode]
        check(data["files"])
        assert len(data["arms"]) == 21
        n = {"full": 271, "half": 270}[mode]
        items = {}
        for seed in SEEDS:
            name = f"learn_{mode}_{seed}.json"
            assert name in data["files"]
            d = read(name)
            check(d["source"])
            assert (
                d["mode"] == mode
                and d["seed"] == seed
                and d["steps"] == 192
                and d["device"] == "cpu"
            )
            assert (
                len(d["records"]) == 7 and len({r["stream"] for r in d["records"]}) == 1
            )
            for row in d["records"]:
                one(row, n)
                key = str(seed) + "_" + row["model"]
                assert key not in items
                record = data["arms"][key]
                assert (
                    row["train"] == record["time"]
                    and row["parameters"] == record["parameters"]
                    and row.get("physical") == record["physical"]
                )
                items[key] = remeasure(record, phys["rows"], order)
                totals["records"] += 1
                if row["model"] in ("phase", "plain"):
                    r = row["physical"]
                    assert r["n"] == n and r["price_words"] == n * 25 * 32
                    totals["words"] += r["price_words"]
                    totals["queries"] += n
                    totals["changed"] += r["changed"]
                    totals["max_error"] = max(totals["max_error"], r["max_gap"])
        d = {}
        for method in ARMS:
            keys = [str(k) + "_" + method for k in SEEDS]
            rows = [data["arms"][k] for k in keys]
            assert len({r["parameters"] for r in rows}) == 1
            a = [r["test"] for r in rows]
            hit = 0
            miss = 0
            for k, seed in zip(keys, SEEDS, strict=True):
                for x, y in zip(items[str(seed) + "_phase"], items[k], strict=True):
                    hit += int(x and not y)
                    miss += int(y and not x)
            d[method] = dict(
                params=rows[0]["parameters"],
                strict=[r["both"] for r in a],
                dev=[r["dev"]["both"] for r in rows],
                mean={
                    k: mean(r[k] for r in a)
                    for k in ("both", "main", "para", "near", "other")
                },
                new_para=[mean(r["new_para"][0] for r in a), a[0]["new_para"][1]],
                phase_only=hit,
                other_only=miss,
                wall_median=median(r["time"] for r in rows),
                wall_inference=median(r["inference"] for r in rows),
            )
        reference[mode] = d
    assert totals["records"] == 42
    with open("learned_routes.json", "rb") as f:
        return dict(
            source=hashlib.sha256(f.read()).hexdigest(), totals=totals, splits=reference
        )


if __name__ == "__main__":
    print(json.dumps(run(), allow_nan=False, indent=1))
