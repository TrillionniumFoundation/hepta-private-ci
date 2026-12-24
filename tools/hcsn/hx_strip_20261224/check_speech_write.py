"""Verify multi-speaker selection, time-to-target, and official replay without PyTorch."""

from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean, median
from check_shd import SEEDS
from speech_choice import choose

HASHES = {
    "check_auditory.py": "722fe51aff25f7c4c450bf71cddfe640eb8f8689045981159dd539018d91032c",
    "speech_apply.py": "24d5e6816895d8ada5c63fa001bc1958a0da9ef21358a2180997dd0989f15f1b",
    "speech_choice.py": "b04b91858e300b8bdbcbf7cfccff6c5684f3990cc754d7c9b02615fb25cb0308",
    "speech_folds.py": "dfdf85de116f226ae3eba65ef8f82e8a9de48bf210d6d0a85adffcd13fea0e10",
    "speech_projection.py": "ed0ba9357c4d62d4dcacc0dcbcf5292dc09403c264b18e7c21665c77c1965ec4",
    "speech_validation.py": "360a6f210b09135b74ac64f89bcaedbde4531af791bda91ad242e0d04a908f65",
    "speech_folds.json": "6186a26791ed77245fc5f3e783cae2d175422831c1db72072f233ea7f19c0050",
    "voices_a.json": "47cf964e6cf46fe93fb7c8fee7d4e248d3508364027919500f7f7adb7ba529f1",
    "voices_b.json": "b348cf0b30a6195474c0a005ac7aacf7495f60aae9276016093f1b5545b756da",
    "voices_c.json": "a8a7c7e7cd9a6e32a03ae389f7290c12b875fca32a419a269f9fba620988b6fe",
    "voice_rule.json": "a36c814915a94228570299abf4559a1a3302312a705744b6eb1d85936dc50b4f",
    "vtest_a.json": "28d90d2f7b7cbf58ef28f961c8a58f5d367138f8fb87cbb8224a77e8f0bb49e6",
    "vtest_b.json": "a6249cc2ca95f93517ef2852010e1224dfa6b96613f38d72e5309e29f0911285",
    "vtest_c.json": "0b821df5b659272bd32769e130488a62e52c00bdc2b66441ffadb220fb18f910",
}


def data(name):
    return json.loads(Path(name + ".json").read_bytes())


def read_parts(prefix):
    return [r for key in "abc" for r in data(prefix + "_" + key)]


def rate(record, counts):
    return mean(Fraction(k, n) for k, n in zip(record, counts, strict=True))


def validation(rule):
    folds = data("speech_folds")
    train = data("shd_counts")["train"]
    rows = read_parts("voices")
    assert [r["seed"] for r in rows] == list(SEEDS)
    passed = {name: [[], [], []] for name in ["original", "selected", "bp", "warm"]}
    for i, (row, fold) in enumerate(zip(rows, folds, strict=True)):
        n = fold["valid"]
        assert i == fold["fold"] == row["fold"]
        assert n == [train["speakers"][a] for a in fold["speakers"]]
        assert fold["ntrain"] + sum(n) == 8156
        assert len(fold["inputs"]) == 5 and min(fold["fit"], fold["convert"], row["search"]) > 0
        assert len(row["grid"]) == 72 and row["grid"][0] == row["original"]["correct"]
        traces = dict(
            original=[row["original"]],
            selected=[dict(correct=row["grid"][rule["index"]], fit=row["search"], validation=0)],
            bp=row["bp"],
            warm=row["warm"],
        )
        for tag, series in traces.items():
            if tag in ("bp", "warm"):
                assert [x["epoch"] for x in series] == list(range(1, 13))
                for a, b in zip(series, series[1:]):
                    assert 0 < a["fit"] < b["fit"] and 0 < a["validation"] < b["validation"]
            for k, th in enumerate((80, 82, 85)):
                for r in series:
                    if rate(r["correct"], n) * 100 >= th:
                        passed[tag][k].append((i, r.get("epoch", 0), r["fit"] + r["validation"]))
                        break
        for v in row["grid"] + [p["correct"] for t in traces.values() for p in t]:
            assert all(0 <= a <= b for a, b in zip(v, n, strict=True))
    assert {k: [len(p) for p in x] for k, x in passed.items()} == {
        "bp": [1, 0, 0],
        "warm": [1, 0, 0],
        "original": [0, 0, 0],
        "selected": [0, 0, 0],
    }
    print("first hits 80/82/85", passed)
    print(
        "fold setup",
        sum(m["fit"] + m["convert"] for m in folds),
        "grid",
        sum(r["search"] for r in rows),
    )
    for name in ("bp", "warm"):
        print(name, "total", sum(r[name][-1]["fit"] + r[name][-1]["validation"] for r in rows))


def main():
    for p, h in HASHES.items():
        assert sha256(Path(p).read_bytes()).hexdigest() == h, p
    rule = choose(Path.cwd())
    assert rule == data("voice_rule") and rule["index"] == 5 and rule["epoch"] == 11
    assert max(rule["bp"]) == rule["bp"][rule["epoch"] - 1]
    validation(rule)
    previous = {(r["seed"], r["method"]): r for r in data("speech_bands")["results"]}
    rows = read_parts("vtest")
    assert [r["seed"] for r in rows] == list(SEEDS)
    n = data("shd_counts")["test"]["speakers"]
    metrics = {}
    for row in rows:
        for old, new in (("hcsn", row["bp"][-1]), ("write", row["original"])):
            source = previous[row["seed"], old]
            assert all(new[k] == source[k] for k in ("pred", "correct", "speakers"))
        for tag in ("original", "selected", "bp", "warm"):
            trace = row[tag] if tag in ("warm", "bp") else [row[tag]]
            if len(trace) > 1:
                assert [t["epoch"] for t in trace] == [rule["epoch"], 12]
            for r in trace:
                assert r["correct"] == sum(r["speakers"])
                assert all(0 <= x <= b for x, b in zip(r["speakers"], n, strict=True))
                assert min(r["fit"], r["query"]) > 0 and len(bytes.fromhex(r["pred"])) == 32
                metrics.setdefault(tag + str(r.get("epoch", "")), []).append(r)
    for tag, total in zip(
        ("original", "selected", "warm11", "warm12", "bp11", "bp12"),
        (9245, 9502, 9398, 9410, 9636, 9636),
        strict=True,
    ):
        v = metrics[tag]
        assert len(v) == 5 and sum(t["correct"] for t in v) == total
        u = sum(sum(t["speakers"][4:6]) for t in v)
        print(
            tag,
            "all, new, seen, equal, fit, query",
            total / 11320,
            u / 9200,
            (total - u) / 2120,
            float(mean(rate(t["speakers"], n) for t in v)),
            median(t["fit"] for t in v),
            median(t["query"] for t in v),
        )


if __name__ == "__main__":
    main()
