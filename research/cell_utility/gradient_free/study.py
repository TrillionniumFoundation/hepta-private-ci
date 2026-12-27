"""Use the original scoring and timing conventions for all four methods."""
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
from . import g1

CONTROL = ("bp", "column_search", "variable_projection")
METHODS = (*CONTROL, "g1")


def trial(raw, seed, method, inner=False):
    start = perf_counter_ns()
    data = tuned.inner_data(raw)[0] if inner else h.decode(raw)
    loaded = perf_counter_ns()
    worker = (g1.train(data, seed) if method == "g1" else h.train(data, seed, method))
    trace = []
    for _ in h.CHECKPOINTS:
        record = next(worker)
        now = perf_counter_ns()
        trace.append(dict(**record, total_ms=(now-start)/1e6, model_ms=(now-loaded)/1e6))
    return dict(decode_ms=(loaded-start)/1e6, trace=trace, **next(worker))


def run(raw, inner):
    seeds = tuned.INNER if inner else h.SEEDS
    methods = ("g1", "column_search") if inner else METHODS
    repeat = 1 if inner else h.REPEATS
    results = {}
    for seed in seeds:
        rng = np.random.default_rng(10000+seed)
        arms = {m: [] for m in methods}
        for _ in range(repeat):
            for method in rng.permutation(methods).tolist():
                arms[method].append(trial(raw, seed, method, inner))
        results[seed] = {k: h.combine(v) for k, v in arms.items()}
    summary = {}
    for m in methods:
        records = [a[m] for a in results.values()]
        if inner:
            summary[m] = dict(mean_accuracy=float(np.mean([r["trace"][-1]["dev_accuracy"]
                                                          for r in records])),
                              mean_fit=float(np.mean([r["trace"][-1]["fit"] for r in records])),
                              hits={k: sum(r["first"][k] is not None for r in records)
                                    for k in h.TARGETS})
        else:
            summary[m] = h.summary(results, m)
    sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
               for p in (Path(__file__), Path(g1.__file__), Path(h.__file__), Path(tuned.__file__))}
    return dict(inner=inner, sources=sources, archive=h.SHA, repeats=repeat,
                results=results, summary=summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inner", action="store_true")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(json.dumps(run(sys.stdin.buffer.read(), args.inner), allow_nan=False, separators=(",", ":")))
