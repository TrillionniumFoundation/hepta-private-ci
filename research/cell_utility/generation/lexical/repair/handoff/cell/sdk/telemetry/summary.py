"""Recompute the reported operational comparisons from released counts only."""
from collections import Counter
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAIN = ("gpt", "claude", "o4", "mini")


def load(name):
    return json.loads((HERE/name).read_text())


def combine(rows):
    return sum((Counter(x) for x in rows), Counter())


def means(rows):
    return {field: round(sum(row[field] for row in rows)/len(rows), 9)
            for field in ("task_bits", "task_brier")}


def aggregate(data, alerts, order):
    targets = [data["targets"][key] for key in order]
    count = combine(alerts[key]["coverage"] for key in order)
    meta = combine(alerts[key]["metadata"] for key in order)
    proposals = {name: combine(alerts[key]["rules"][name] for key in order)
                 for name in alerts[order[0]]["rules"]}
    stats = {}
    for name in targets[0]["models"]:
        rows = [t["models"][name] for t in targets]
        fee = combine(r["bytes"] for r in rows)
        total = combine({k: r[k] for k in ("alerts", "hits", "misses")} for r in rows)
        stats[name] = dict(**means(rows), **total, **fee)
    simple = {m: sum(t[m]["log"] for t in targets) for m in ("fixed", "zlib")}
    simple["no_order"] = sum(t["histogram"] for t in targets)
    oracle = {k: round(sum(t["entropy"][k]["bits"] for t in targets), 6) for k in targets[0]["entropy"]}
    return dict(records=count, metadata=meta, models=stats, rules=proposals, simple=simple, best_fixed_bits=oracle)


def summary():
    data, alerts = load("results.json"), load("alerts.json")
    other = [k for k in data["targets"] if k not in MAIN]
    extra = {}
    for name, item in data["sensitivity"].items():
        case = item["result"]
        extra[name] = {}
        for method in ("LL", "LAB", "LBA", "online"):
            rows = [case[k][method] for k in MAIN]
            totals = combine({k: row[k] for k in ("events", "training", "length", "hits", "alerts", "errors")}
                             for row in rows)
            extra[name][method] = dict(**totals, **means(rows))
    return dict(main=aggregate(data, alerts, MAIN), other=aggregate(data, alerts, other), controls=extra)


if __name__ == "__main__":
    print(json.dumps(summary(), sort_keys=True, indent=2))
