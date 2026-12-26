"""Outer comparison. The response triple, forced deadline and seed are shared in each contrast."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import multiprocessing as mp
import os
from pathlib import Path
import numpy as np
from av_data import digest, dump
from av_opt import ETA
from exit_fit import LABELS, panel, sources
from exit_tree import CONSTANT, FEES, Exit, POLICY, propose
from resource_opt import require


def lock():
    d = json.loads(Path("exit-freeze.json").read_bytes())
    require(d["sources"] == sources() and d["rows"] == 512 and d["policies"] == len(POLICY),
            "decisions")
    return d["models"]


def support(rule):
    return rule["support"] if "support" in rule else [[rule["policy"], 1.]]


def forecast(p, rule, info):
    prob = np.zeros(len(POLICY))
    n = len(p.history)
    arrival = np.zeros((n, 4))
    allowed = np.zeros(4)
    for k, w in support(rule):
        prob[k] += w
        end = propose(p.history, k)
        allowed += np.bincount(end, p.law.w, minlength=4)*w
        for t in range(4):
            arrival[np.arange(n), np.minimum(end, t)] += w/4.
    require(abs(arrival.sum(1)-1.).max() < 1.e-12 and arrival.min() >= 0., "stopping law")
    dist = p.law.w @ arrival
    observed = float(dist @ np.arange(4))
    score = {k: float(p.law.w @ (arrival*v).sum(1)) for k, v in info.items()}
    value = p.forecast(prob)
    ce = -float(np.log(p.law.expected(value)))/ETA
    return value, dict(**score, ce=ce, extra_reads=observed, saved=1.5-observed,
                       posted=p.fee*observed/256., allowed=allowed.tolist(), delivered=dist.tolist())


def contrast(law, x, y):
    if np.array_equal(x, y):
        return dict(lower=0., independent=0., upper=0., gap=0., error=0.)
    r = law.contrast(x, y)
    return dict(lower=r["lower"], independent=r["independent"], upper=r["upper"],
                gap=max(r[k]["gap"] for k in ("ab", "ba")),
                error=max(row["error"] for k in ("ab", "ba") for row in r[k]["history"]))


def score(pair):
    name, fee = pair
    meta = FIT[str(fee)]
    p = Exit(LAW, HISTORY, COSTS[name], fee)
    measures = {}
    cache, values = {}, {}
    for label, spec in [("continue", {"policy": int(CONSTANT[-1])}), *meta[name].items()]:
        key = str(support(spec))
        if key not in cache:
            v, row = forecast(p, spec, INFO[name])
            cache[key] = v, dict(**row, vs_continue=contrast(LAW, v, p.b))
        values[label], measures[label] = cache[key]
    pairs = {}
    for first, other in [("robust", "fixed_robust"), ("independent", "fixed_independent"),
                        ("robust", "independent"), ("mixed", "robust")]:
        pairs[first+"__"+other] = contrast(LAW, values[first], values[other])
    if name != "leak_fixed":
        ref = "leak_fixed"
        q = Exit(LAW, HISTORY, COSTS[ref], fee)
        base = forecast(q, meta[ref]["robust"], INFO[ref])[0]
        pairs["robust__leak_fixed_robust"] = contrast(LAW, values["robust"], base)
    print(name, fee, "%.7g" % measures["robust"]["vs_continue"]["lower"],
          "%.7g" % pairs["robust__fixed_robust"]["lower"], "%.4f" % measures["robust"]["saved"],
          flush=True)
    return name, fee, dict(measures=measures, pairs=pairs)


def run(root):
    global FIT, LAW, HISTORY, COSTS, INFO
    FIT = lock()
    LAW, HISTORY, COSTS, INFO = panel(root, "outer")
    result = {str(k): {} for k in FEES}
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        for name, fee, row in pool.map(score, product(LABELS, FEES)):
            result[str(fee)][name] = row
    return dict(rows=len(LAW.w), cells=len(LAW.index), models=result,
                nodes=np.bincount(HISTORY[:, 2], minlength=8).tolist(),
                sources={k: digest(k) for k in ("exit-freeze.json", "exit_eval.py",
                        "audience-outer-bank.json", "audience-outer.json")})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("exit-results.json"), run(Path(os.environ["AV_CACHE"])))
