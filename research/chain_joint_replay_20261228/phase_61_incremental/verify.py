"""Recompute the paired public development comparison with Python's standard library."""
from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
PINS = {
    "predictions.json": "69851594ee6608982344d22f6623dd680f073c374ac6d7529d8e64f1538d10a6",
    "scores.json": "e56ce92c71aea77e705d6f77dca14f3173d6ac08199426fa732702df0bc2054b",
    "operator61.py": "e1ea0ea421b036bc41066d31d539fed86921a9f00c7b6d1a12405ad9503f60b7",
    "evaluation_a.json": "3f1539561faa72bdeed4a2f32f9de091853ff0ef90a8f00e05fe6412a9428092",
    "evaluation_b.json": "4f72af92d4a04633564bd2e78b1843d4901bd8bcffaf718c6c60e74e13680e08",
    "consumer.json": "fce99bef127ff2c1cc3d5eb79c133383b690c463772636922dead6d0da4c6545",
    "labels.json": "17a1eb5ffce35c0dbfef4214b83c1020aeed06593ea6fb820ca2c4fcb895d102"
}
PARTS = ("evaluation_a", "evaluation_b", "consumer")
SIZES = ((317, 28), (120, 29), (347, 30))
COLUMNS = ["candidate","current","best_single","mean_merge","pooled","without_0","without_1","without_2","base","expert_0","expert_1","expert_2","merge"]
BUNDLE = "3eca8a230656522c3b6509fbf736968d8ab98b3b60a6e7e140938868de428e34"


def need(condition, label):
    if not condition:
        raise ValueError(label)


def checked(name):
    raw = (HERE / name).read_bytes()
    need(sha256(raw).hexdigest() == PINS[name], name)
    return json.loads(raw) if name.endswith(".json") else raw


def compare(x, y, strata):
    total = [int(a) - int(b) for a, b in zip(x, y, strict=True)]
    averages = [Fraction(sum(total[i] for i in ids), len(ids)) for ids in strata.values()]
    macro = sum(averages) / len(averages)
    leave = [(sum(averages) - a) / (len(averages) - 1) for a in averages]
    return dict(wins=total.count(1), losses=total.count(-1), ties=total.count(0),
                macro_fraction=str(macro), macro_pp=round(100 * float(macro), 6),
                file_wins=sum(a > 0 for a in averages), file_losses=sum(a < 0 for a in averages),
                leave_one_file_pp=[round(100 * float(z), 6) for z in (min(leave), max(leave))])


def main():
    checked("operator61.py")
    records, curves, labels = checked("predictions.json"), checked("scores.json"), checked("labels.json")
    need(records["primary"] == "quadratic" and records["source"] == "878b8f9bbdd03b642ff9745283126232fa83210e", "policy")
    need(curves["decision"] == "NO_UPDATE" and curves["future_window"] is False, "scope")
    need(curves["prediction_pin"] == PINS["predictions.json"], "prediction identity")
    need(records["training_sizes"] == [540, 465, 371] and records["file_counts"] == [57, 56, 54], "training")
    ids, truth, windows = [], [], []
    hits, strata = defaultdict(list), defaultdict(list)
    for p, (size, count) in zip(PARTS, SIZES, strict=True):
        ref = checked(p + ".json")
        need(ref["bundle"] == BUNDLE and ref["columns"] == COLUMNS and ref["partition"] == p, "native scope")
        need(ref["selected_reference"] == "best_single" and len(ref["rows"]) == len(labels[p]) == size, "reference")
        need({row[1] for row in ref["rows"]} == set(range(count)), "file coverage")
        windows.append(slice(len(ids), len(ids) + size))
        for (task, cluster, values), label in zip(ref["rows"], labels[p], strict=True):
            need(re.fullmatch("[a-f0-9]{64}", task) and type(label) is int and 0 <= label < 3, "task")
            strata[(p, cluster)].append(len(ids))
            ids.append(task)
            truth.append(label)
            for k, ok in zip(COLUMNS, values, strict=True):
                need(type(ok) is bool, "correctness")
                hits[k].append(ok)
    need(len(ids) == len(set(ids)) == curves["tasks"] == 784 and len(strata) == curves["files"] == 87, "coverage")
    need(sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest() == records["order"], "order")
    need(hits["expert_1"] == hits["best_single"] and hits["merge"] == hits["mean_merge"], "controls")
    expected = {"signed_256", "lexical", "mixture", "quadratic"}
    need(set(records["curves"]) == set(curves["scores"]) == expected, "arms")
    for arm, series in records["curves"].items():
        need(len(series) == 3, "updates")
        for j, (r, score) in enumerate(zip(series, curves["scores"][arm], strict=True), 1):
            need(r["n"] == sum(records["training_sizes"][:j]) and r["generation"] == j, "prefix")
            need(0 <= r["residual"] < 1e-8 and 0 <= r["fresh_error"] < 1e-8, "solver tolerance")
            need(all(type(v) is int and 0 <= v < 3 for v in r["prediction"]), "prediction")
            row = [p == label for p, label in zip(r["prediction"], truth, strict=True)]
            need(sum(row) == score["correct"] and [sum(row[w]) for w in windows] == score["by_partition"], "correct")
            macro = sum(Fraction(sum(row[i] for i in idx), len(idx)) for idx in strata.values()) / len(strata)
            need(abs(float(macro) - score["macro_file"]) < 1e-12, "macro")
            if j > 1:
                paired = compare(row, hits[arm + str(j-1)], strata)
                need([paired["wins"], paired["losses"]] == [score["gained"], score["lost"]], "forgetting")
            hits[arm + str(j)] = row
    for arm in expected:
        paired = compare(hits["quadratic3"], hits[arm + "3"], strata)
        need([paired["wins"], paired["losses"]] == curves["paired_final"][arm], "contrast")
    result = {"tasks": len(ids), "files": len(strata), "decision": "NO_UPDATE", "production": False,
              "correct": {k: sum(x) for k, x in hits.items()},
              "comparison": {x + "_vs_" + y: compare(hits[x], hits[y], strata) for x, y in [
                  ("candidate", "best_single"), ("candidate", "expert_2"), ("candidate", "pooled"),
                  ("signed_2563", "pooled"), ("quadratic3", "lexical3"), ("quadratic3", "pooled"),
                  ("quadratic3", "mixture3")]}}
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
