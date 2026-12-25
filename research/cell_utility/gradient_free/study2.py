"""G2 uses the same checkpoints and original controls as G1."""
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
from . import g2, study


def trial(raw, seed, inner):
    start = perf_counter_ns()
    data = tuned.inner_data(raw)[0] if inner else h.decode(raw)
    loaded = perf_counter_ns()
    worker = g2.train(data, seed)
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
    score = float(np.mean([r["g2"]["trace"][-1]["dev_accuracy"] for r in results.values()]))
    floor = baseline["summary"]["column_search"]["mean_accuracy"]
    return dict(g2=score, random=floor, passes=score >= floor)


def run(raw, inner):
    path = Path(__file__).parent
    seeds = tuned.INNER if inner else h.SEEDS
    methods = ("g2",) if inner else (*study.CONTROL, "g2")
    repeat = 1 if inner else h.REPEATS
    sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
               (Path(__file__), Path(g2.__file__), Path(study.__file__), Path(h.__file__),
                Path(tuned.__file__), path/"g1.py")}
    baseline = json.loads((path/"inner.json").read_bytes())
    if not inner:
        record = json.loads((path/"inner2.json").read_bytes())
        if not record["inner"] or record["sources"] != sources:
            raise ValueError("inner source drift")
        prior = {int(k): v for k, v in record["results"].items()}
        if not gate(prior, baseline)["passes"]:
            raise ValueError("G2 failed its training-only gate")
    results = {}
    for seed in seeds:
        rng = np.random.default_rng(3000+seed)
        arms = {m: [] for m in methods}
        for _ in range(repeat):
            for method in rng.permutation(methods).tolist():
                arms[method].append(trial(raw, seed, inner) if method == "g2"
                                    else study.trial(raw, seed, method))
        results[seed] = {k: h.combine(v) for k, v in arms.items()}
    summary = gate(results, baseline) if inner else {m: h.summary(results, m) for m in methods}
    return dict(inner=inner, sources=sources, archive=h.SHA, repeats=repeat,
                results=results, summary=summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inner", action="store_true")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(json.dumps(run(sys.stdin.buffer.read(), args.inner), allow_nan=False, separators=(",", ":")))
