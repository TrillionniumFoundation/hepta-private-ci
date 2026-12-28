"""Verify local public test-source predictions. Does not train or select a model."""
from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
PINS = {"frozen63.py": "65387acb56c9017a9cefed608f4a378f0b8884ffa7e910f1e1559c8d888b3120",
        "forecast.json": "21d2ea9b5eccb33aef323548b1898041d271fa8e70a291a9d50a59b985f37df7",
        "truth.json": "b22eaf0ea48a27e40bfc07cb4c9d02f03c3840d655dc00dfb27df3b7ecc8f612",
        "report.json": "48642f33c210641c2c7d8c45bee3a72a1a0314b5b76d3d769de1d2c5401e9f3d"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(name):
    raw = (HERE / name).read_bytes()
    require(sha256(raw).hexdigest() == PINS[name], name)
    return json.loads(raw) if name.endswith(".json") else None


def mean(x, group):
    return Fraction(sum(x[k] for k in group), len(group))


def evaluate():
    read("frozen63.py")
    report, forecast, truth = read("report.json"), read("forecast.json"), read("truth.json")
    require(report["release"] == "NO_UPDATE" and report["independent"] is False, "scope")
    require(report["forecast"] == PINS["forecast.json"] and
            forecast["origin"] == "69851594ee6608982344d22f6623dd680f073c374ac6d7529d8e64f1538d10a6", "lineage")
    require((forecast["primary"], forecast["reference"]) == ("quadratic3", "lexical3"), "comparison")
    m = forecast["metadata"]
    require(m["files_considered"] == 88 and m["distinct"] == m["previous"] + m["cross_file"] + m["retained"] == 742, "census")
    require(m["retained"] == len(truth) == 546, "sample size")
    strata, by_label = defaultdict(list), defaultdict(list)
    for i, (key, label) in enumerate(truth):
        require(label in (0, 1, 2) and re.fullmatch("[a-f0-9]{64}", key), "label")
        strata[key].append(i)
        by_label[label].append(i)
    require(len(strata) == report["files"] == 85, "groups")
    require(all(len({truth[i][1] for i in g}) == 1 for g in strata.values()), "group label")
    require([len(by_label[j]) for j in range(3)] == report["counts"] == [231, 51, 264], "classes")
    columns = forecast["predictions"]
    require(columns["expert1"] == columns["best_single"], "native reference")
    require(len(columns) == 20 and set(columns) == set(report["metrics"]), "candidates")
    hits, summary = {}, {}
    for name, col in columns.items():
        require(len(col) == 546 and all(type(c) is int and c in (0, 1, 2) for c in col), "prediction")
        row = [label == y for (_, label), y in zip(truth, col)]
        hits[name] = row
        scores = report["metrics"][name]
        per_file = sum(mean(row, group) for group in strata.values()) / len(strata)
        per_class = [mean(row, by_label[i]) for i in range(3)]
        require(sum(row) == scores["n"] and float(per_file) == scores["file"], "score")
        require([float(v) for v in per_class] == scores["class"] and
                float(sum(per_class) / 3) == scores["balanced"], "class score")
        summary[name] = [sum(row), round(float(per_file), 6), round(scores["balanced"], 6)]
    paired = {}
    for name, expected in report["contrasts"].items():
        gap = [int(a) - int(b) for a, b in zip(hits["quadratic3"], hits[name])]
        gains = [mean(gap, rows) for rows in strata.values()]
        require([gap.count(1), gap.count(-1), sum(x > 0 for x in gains), sum(x < 0 for x in gains)] == expected, "pairs")
        leave = [(sum(gains) - d) / (len(gains) - 1) for d in gains]
        paired[name] = {"pair_counts": expected, "macro_fraction": str(sum(gains) / len(gains)),
                        "range_without_one_file_pp": [round(100 * float(x), 6) for x in (min(leave), max(leave))]}
    return {"scores": summary, "paired": paired, "decision": report["release"],
            "class_files": [len({truth[i][0] for i in by_label[k]}) for k in range(3)],
            "largest_file": max(map(len, strata.values()))}


if __name__ == "__main__":
    print(json.dumps(evaluate(), sort_keys=True, indent=2))
