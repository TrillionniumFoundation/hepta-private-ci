"""Reconstruct all prices from the released integer counters, including the shared catalog."""
from itertools import product
from pathlib import Path
import json

MODES = ("G", "I", "V", "HS", "HA", "HM", "QS", "QA", "QM", "RS", "RA", "RM")
PAIRS = ("HM HS", "HA HS", "HM HA", "QM QS", "QA QS", "QM QA", "RM RS", "RA RS", "RM RA",
         "HM V", "HM QM", "QM RM", "HM G", "HM I", "QM G", "QM I", "RM G", "RM I")


def bill(record, kind, delay, code):
    rows = [record["panel"][f"{kind}_{delay}_{i}"][code] for i in range(6)]
    timing, frames, receipt, actions, single, joined = [
        [sum(parts) for parts in zip(*arrays, strict=True)]
        for arrays in zip(*rows, strict=True)]
    for i, key in enumerate(("wall", "cpu")):
        timing[i] += sum(record["stages"][f"tools_{b}"][key] for b in range(6))
        timing[i] += record["teacher"][key] if code[0] in "VH" else 0
    if code[0] in "VH":
        for vector in record["teacher"]["messages"].values():
            for j, part in enumerate(vector):
                frames[j] += part
    for j in (4, 6):
        receipt[j] = max(row[2][j] for row in rows)
    return timing, frames, receipt, actions, single, joined


def compare(record, kind, delay, a, b):
    result = {}
    first = bill(record, kind, delay, a)
    second = bill(record, kind, delay, b)
    for j, key in enumerate(("wall", "cpu", "service")):
        total = first[0][j]-second[0][j]
        arms = [record["panel"][f"{kind}_{delay}_{i}"] for i in range(6)]
        pairs = [arm[a][0][j]-arm[b][0][j] for arm in arms]
        result[key] = dict(delta_ns=total, wins=sum(v < 0 for v in pairs),
                           drop_one_ns=[total-v for v in pairs])
    result["pairs"] = first[1][0]-second[1][0]
    result["bytes"] = sum(first[1][1:3])-sum(second[1][1:3])
    return result


if __name__ == "__main__":
    x = json.loads(Path(__file__).with_name("results.json").read_text())
    for k, d in product(("common", "separate"), (12, 0)):
        for mode in MODES:
            print(k, d, mode, bill(x, k, d, mode))
        for pair in PAIRS:
            print(k, d, pair, json.dumps(compare(x, k, d, *pair.split())))
