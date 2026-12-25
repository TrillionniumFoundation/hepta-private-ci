"""On the existing outer panel, price frozen, text-preserving stopping rules."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import multiprocessing as mp
import os
from pathlib import Path
import numpy as np
from av_data import digest, dump
from av_opt import ETA
from exit_eval import contrast, forecast, lock as raw_lock, support
from exit_tree import CONSTANT, Exit, FEES, POLICY, propose
from exit_fit import LABELS
from resource_opt import require
from guarded_vote_fit import Protected, data, sources


def lock():
    book = json.loads(Path("stable-freeze.json").read_bytes())
    require(book["rows"] == 512 and book["sources"] == sources(), "guard fit")
    return book["models"]


def record(p, spec):
    values = p.mixture(spec)
    n = len(p.history)
    w = p.law.w
    total = {}
    dist = np.zeros(4)
    for _, metrics, controls in p.runs:
        u = np.zeros((n, 4))
        for k, q in support(spec):
            attempted = propose(p.history, k)
            approved = controls[1, np.arange(n), attempted]
            require((approved >= attempted).all(), "planned")
            for t in range(4):
                u[np.arange(n), np.minimum(t, approved)] += q/4.
        require(abs(u.sum(1)-1.).max() < 1.e-11, "arrival")
        dist += (w @ u)/len(p.runs)
        for key, r in metrics.items():
            m = float(w @ (u*r).sum(1))
            if key in ("exact", "characters"):
                require(abs(m-w @ r.mean(1)) < 1.e-11, "text")
            total[key] = total.get(key, 0.)+m/len(p.runs)
    return values, dict(**total, delivered=dist.tolist(), saved=float(1.5-dist @ np.arange(4)),
                       ce=float(-np.log(p.law.expected(values))/ETA), vs_continue=contrast(p.law, values, p.b))


def raw(name, fee):
    runs = MODELS[name]
    model = Exit(LAW, HISTORY, np.mean([q[0] for q in runs], 0), fee)
    return forecast(model, UNGUARDED[str(fee)][name]["robust"],
                    {k: np.mean([q[1][k] for q in runs], 0) for k in runs[0][1]})


def score(pair):
    name, fee = pair
    book = FIT[str(fee)]
    p = Protected(LAW, HISTORY, MODELS[name], fee)
    meta, values, cache = {}, {}, {}
    for label, rule in [("continue", {"policy": int(CONSTANT[-1])}), *book[name].items()]:
        key = str(support(rule))
        if key not in cache:
            cache[key] = record(p, rule)
        values[label], meta[label] = cache[key]
    x = values["robust"]
    other, scores = raw(name, fee)
    pairs = {tag: contrast(LAW, x, y) for tag, y in (("fixed", values["fixed_robust"]),
            ("unguarded", other), ("independent", values["independent"]))}
    pairs["mix_over_pure"] = contrast(LAW, values["mixed"], x)
    if name != "leak_fixed":
        q = Protected(LAW, HISTORY, MODELS["leak_fixed"], fee)
        pairs["L"] = contrast(LAW, x, q.mixture(book["leak_fixed"]["robust"]))
    maximum = np.zeros(3)
    for _, _, controls in p.runs:
        maximum += np.array([1.5, .75, .25, 0.])[controls[:, :, 0]] @ LAW.w/len(p.runs)
    require(np.diff(maximum).min() >= -1.e-10 and maximum[1]+1.e-10 >= meta["robust"]["saved"],
            "oracle order")
    print(name, fee, "%.7g" % meta["robust"]["vs_continue"]["lower"],
          "%.4f" % meta["robust"]["saved"], flush=True)
    return name, fee, dict(measures=meta, maximum=maximum.tolist(), pairs=pairs, unguarded=scores)


def run(root):
    global LAW, HISTORY, MODELS, FIT, UNGUARDED
    FIT, UNGUARDED = lock(), raw_lock()
    LAW, HISTORY, MODELS = data(root, "outer")
    rows = {str(k): {} for k in FEES}
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        for name, fee, row in pool.map(score, product(LABELS, FEES)):
            rows[str(fee)][name] = row
    return dict(rows=len(LAW.w), models=rows, sources={k: digest(k) for k in
                ("stable_eval.py", "stable-freeze.json", "exit-results.json", "audience-outer-bank.json")})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("stable-results.json"), run(Path(os.environ["AV_CACHE"])))
