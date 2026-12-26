"""Single held evaluation, exact control budgets and paired outcomes by connected component."""
from fractions import Fraction
import json
import sys

import numpy as np
from unknown_api import HERE, MODELS, grouped, load, need, simple, split
from unknown_features import Blocks
from unknown_fit import bucket, dot, neural, select


def metric(rows, pred):
    return dict(n=len(rows), groups=len({r.group for r in rows}),
                correct=sum(int(r.answer == v) for r, v in zip(rows, pred, strict=True)),
                included=sum(int(v in r.target) for r, v in zip(rows, pred, strict=True)),
                fraction=str(grouped(rows, pred)))


def measure(rows, predictions, costs):
    masks = {"all": lambda r: True, "large": lambda r: r.fold == 0, "small": lambda r: r.fold != 0,
             "single": lambda r: r.number < 200, "parallel": lambda r: r.number >= 200}
    masks.update({"fold"+str(j): (lambda r, h=j: r.fold == h) for j in range(1, 5)})
    out = {}
    for label, yes in masks.items():
        subset = [r for r in rows if yes(r)]
        out[label] = {}
        for tag, pred in predictions.items():
            scores = metric(subset, [pred[r.number] for r in subset])
            out[label][tag] = dict(**scores, reads=sum(costs[tag][r.number] for r in subset))
    return out


def gates(report):
    all_data = report["all"]
    x = all_data["gate"]
    tests = {}
    for cmp in ("N", "fixed", "swap", "bp", "NDP"):
        y = all_data[cmp]
        ok = (lambda a, b: a >= b) if cmp == "NDP" else (lambda a, b: a > b)
        tests[cmp] = ok(x["correct"], y["correct"]) and ok(Fraction(x["fraction"]), Fraction(y["fraction"]))
    for domain in ("single", "large"):
        a, b = (report[domain][name] for name in ("gate", "fixed"))
        tests[domain] = (a["correct"] >= b["correct"] and Fraction(a["fraction"]) >= Fraction(b["fraction"]))
    need(x["reads"] == all_data["swap"]["reads"], "matched budget")
    tests["less"] = x["reads"] < all_data["NDP"]["reads"]
    return tests


def run(raw):
    lock = json.loads((HERE/"unknown_lock.json").read_bytes())
    data = load(raw)
    cache = Blocks()
    methods = (*MODELS, "first", "overlap", "bp", "fixed", "swap", "gate")
    predictions = {k: [None]*len(data) for k in methods}
    reads = {k: [0]*len(data) for k in methods}
    observations = [None]*len(data)
    for fold, spec in enumerate(lock):
        train, cal, test = split(data, fold)
        check, net = select(train, cal, cache)
        need(check == spec, "different pre-selected model")
        heads = spec["heads"]
        for r in test:
            q, n = r.prompt, r.number
            b = bucket(q, cache, heads)
            use = spec["selection"][b]["selected"]
            paired = {"ND": "NP", "NP": "ND", "N": "N"}[use]
            controls = dict(fixed=spec["fixed"]["selected"], gate=use, swap=paired)
            for label, model in {**{k: k for k in MODELS}, **controls}.items():
                predictions[label][n] = int(dot(q, model, cache, heads).argmax())
                reads[label][n] = len(model)
            predictions["first"][n] = 0
            predictions["overlap"][n] = simple(q)
            predictions["bp"][n] = neural(cache.fetch(q, "NDP"), net)
            reads["first"][n] = reads["overlap"][n] = 1
            reads["bp"][n] = 3
            observations[n] = [fold, r.group, b, use]
    need(all(v is not None for v in observations), "incomplete")
    report = measure(data, predictions, reads)
    return dict(reports=report, decisions=predictions, routing=observations, gates=gates(report))


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), sort_keys=True, separators=(",", ":")))
