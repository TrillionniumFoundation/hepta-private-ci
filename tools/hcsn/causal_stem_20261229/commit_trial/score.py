"""Offline, deterministic scores of a frozen, prefix-stripped event dataset."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from statistics import mean, median

from encoder import CLASSES, REPOSITORIES, predict

ROOT = Path(__file__).resolve().parent


def summarize(data):
    classes = Counter(row["class"] for row in data)
    counts = {label: classes[label] for label in CLASSES}
    lens = [len(row["events"]) for row in data]
    output = {"total": len(data), "classes": counts,
              "all_silent": sum(not any(map(any, row["events"])) for row in data),
              "length": {"min": min(lens), "median": median(lens), "max": max(lens),
                         "total": sum(lens)}}
    for name in ("votes", "last", "ewma", "first_evidence"):
        matrix = [[0] * 4 for _ in range(4)]
        for row in data:
            result = predict(row["events"])[name]
            matrix[CLASSES.index(row["class"])][CLASSES.index(result)] += 1
        correct = sum(row[i] for i, row in enumerate(matrix))
        recall = {label: matrix[i][i] / counts[label] if counts[label] else None
                  for i, label in enumerate(CLASSES)}
        output[name] = {"correct": correct, "accuracy": correct / len(data),
                        "recall": recall, "macro_recall": mean(v for v in recall.values()
                                                             if v is not None),
                        "confusion_truth_rows": matrix}
    return output


def evaluate():
    for line in (ROOT / "FREEZE.sha256").read_text().splitlines():
        digest, name = line.split()
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError("modified frozen source")
    source = (ROOT / "commits.json").read_bytes()
    rows = json.loads(source)
    selection = json.loads((ROOT / "selection.json").read_bytes())
    ids = set()
    for row in rows:
        if (set(row) != {"repo", "sha", "class", "events"} or
                row["repo"] not in REPOSITORIES or row["class"] not in CLASSES or
                not re.fullmatch("[0-9a-f]{40}", row["sha"]) or row["sha"] in ids or
                not row["events"] or any(len(v) != 4 or not all(x in (0, .5, 1) for x in v)
                                         for v in row["events"])):
            raise ValueError("invalid or duplicate row")
        ids.add(row["sha"])
    metrics = {"classes": CLASSES, "sha256": hashlib.sha256(source).hexdigest(),
               "aggregate": summarize(rows), "by_repo": {}}
    for repo in REPOSITORIES:
        selected = [r for r in rows if r["repo"] == repo]
        if len(selected) != selection[repo]["accepted"]:
            raise ValueError("inconsistent selection count")
        metrics["by_repo"][repo] = summarize(selected)
    return metrics


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2, allow_nan=False))
