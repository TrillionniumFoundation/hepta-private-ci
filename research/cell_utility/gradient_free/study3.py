"""Training-only selection of refreshed banks and a gated replication."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np
from threadpoolctl import threadpool_limits

import hybrid as h
import tuned
from . import g3, study


def trial(raw, seed, inner, variant):
    start = perf_counter_ns()
    data = tuned.inner_data(raw)[0] if inner else h.decode(raw)
    loaded = perf_counter_ns()
    worker = g3.train(data, seed, variant)
    trace = []
    for _ in h.CHECKPOINTS:
        record = next(worker)
        now = perf_counter_ns()
        trace.append(dict(**record, total_ms=(now-start)/1e6, model_ms=(now-loaded)/1e6))
    return dict(decode_ms=(loaded-start)/1e6, trace=trace, **next(worker))


def gate(results, baseline):
    if tuple(results) != tuned.INNER:
        raise ValueError("wrong inner seeds")
    if not baseline["inner"] or baseline["archive"] != h.SHA:
        raise ValueError("wrong gate source")
    floor = baseline["summary"]["column_search"]["mean_accuracy"]
    scores = {}
    for variant in g3.VARIANTS:
        rows = [r[variant]["trace"] for r in results.values()]
        if any(tuple(p["step"] for p in row) != h.CHECKPOINTS for row in rows):
            raise ValueError("incomplete trace")
        scores[variant] = dict(
            accuracy=float(np.mean([row[-1]["dev_accuracy"] for row in rows])),
            hits=sum(h.first(row, h.TARGETS["98"]) is not None for row in rows),
            fit=float(np.mean([row[-1]["fit"] for row in rows])),
            total_ms=sum(row[-1]["total_ms"][0] for row in rows))
    selected = max((v for v in scores if scores[v]["accuracy"] >= floor),
                   key=lambda v: (scores[v]["hits"], scores[v]["accuracy"]), default=None)
    return dict(scores=scores, random=floor, selected=selected,
                search_ms=sum(s["total_ms"] for s in scores.values()))


def run(raw, inner):
    path = Path(__file__).parent
    seeds = tuned.INNER if inner else h.SEEDS
    repeat = 1 if inner else h.REPEATS
    sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
               (Path(__file__), Path(g3.__file__), Path(study.__file__), Path(h.__file__),
                Path(tuned.__file__), path/"g1.py", path/"g2.py", path/"inner.json")}
    baseline = json.loads((path/"inner.json").read_bytes())
    methods = g3.VARIANTS
    selection = None
    if not inner:
        record = json.loads((path/"inner3.json").read_bytes())
        if not record["inner"] or record["archive"] != h.SHA or record["sources"] != sources:
            raise ValueError("inner source drift")
        selection = gate({int(k): v for k, v in record["results"].items()}, baseline)
        if not selection["selected"]:
            raise ValueError("G3 failed its training-only gate")
        methods = (*study.CONTROL, selection["selected"])
    results = {}
    for seed in seeds:
        rng = np.random.default_rng(7000+seed)
        arms = {m: [] for m in methods}
        for _ in range(repeat):
            for method in rng.permutation(methods).tolist():
                arms[method].append(trial(raw, seed, inner, method) if method in g3.VARIANTS
                                    else study.trial(raw, seed, method))
        results[seed] = {k: h.combine(v) for k, v in arms.items()}
    summary = gate(results, baseline) if inner else {m: h.summary(results, m) for m in methods}
    return dict(inner=inner, sources=sources, archive=h.SHA, repeats=repeat,
                results=results, summary=summary, selection=selection)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inner", action="store_true")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(json.dumps(run(sys.stdin.buffer.read(), args.inner), allow_nan=False, separators=(",", ":")))
