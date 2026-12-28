"""Shared protocol for fixed-bank exchanges on PenDigits."""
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
from . import g4, study


def train(data, seed, variant, dictionary, checkpoints=h.CHECKPOINTS):
    x, y, dev, truth = data
    bank = dictionary(x, y, seed, variant)
    if bank.shape[1] > 512 or not np.isfinite(bank).all():
        raise ValueError("dictionary outside capacity")
    library = g4.Exchange(x, y, bank)
    previous, error = np.inf, 0.
    predicted = library.objective()
    for step in range(max(checkpoints)+1):
        if step:
            predicted -= library.step()
        if step in checkpoints:
            b, active = library.model()
            w = h.readout(active, y)
            scores = h.inspect(active, y, b, w, dev, truth)
            expected = scores["fit"] * (2*len(x))
            drift = max(abs(predicted-expected), abs(library.objective()-expected))/(2*len(x))
            if drift > 1e-10 or scores["fit"] > previous+1e-11:
                raise ArithmeticError("profile loss increase or cache drift")
            previous, error = scores["fit"], max(error, drift)
            library.reset()
            yield dict(step=step, **scores)
    yield dict(swaps=library.swaps, columns=len(library.cost), exchanges_scored=library.scored,
               retained_bytes=library.nbytes(), hidden_bp=0, output_bp=0,
               stalled=library.stopped, max_drift=error,
               state=hashlib.sha256(b.tobytes()+w.tobytes()).hexdigest())


def trial(raw, seed, inner, variant, dictionary):
    start = perf_counter_ns()
    data = tuned.inner_data(raw)[0] if inner else h.decode(raw)
    loaded = perf_counter_ns()
    worker = train(data, seed, variant, dictionary)
    trace = []
    for _ in h.CHECKPOINTS:
        record = next(worker)
        now = perf_counter_ns()
        trace.append(dict(**record, total_ms=(now-start)/1e6, model_ms=(now-loaded)/1e6))
    return dict(decode_ms=(loaded-start)/1e6, trace=trace, **next(worker))


def gate(results, baseline, variants):
    if tuple(results) != tuned.INNER:
        raise ValueError("wrong inner seeds")
    if not baseline["inner"] or baseline["archive"] != h.SHA:
        raise ValueError("wrong gate source")
    floor = baseline["summary"]["column_search"]["mean_accuracy"]
    scores = {}
    for variant in variants:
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


def run(raw, inner, generation, variants, dictionary, files):
    path = Path(__file__).parent
    seeds = tuned.INNER if inner else h.SEEDS
    repeat = 1 if inner else h.REPEATS
    sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
               (Path(__file__), Path(g4.__file__), Path(study.__file__), Path(h.__file__),
                Path(tuned.__file__), path/"g1.py", path/"inner.json", *(path/name for name in files))}
    baseline = json.loads((path/"inner.json").read_bytes())
    methods = variants
    selection = None
    if not inner:
        record = json.loads((path/f"inner{generation}.json").read_bytes())
        if not record["inner"] or record["archive"] != h.SHA or record["sources"] != sources:
            raise ValueError("inner source drift")
        selection = gate({int(k): v for k, v in record["results"].items()}, baseline, variants)
        if not selection["selected"]:
            raise ValueError(f"G{generation} failed its training-only gate")
        methods = (*study.CONTROL, selection["selected"])
    results = {}
    for seed in seeds:
        rng = np.random.default_rng(5000*generation+seed)
        arms = {m: [] for m in methods}
        for _ in range(repeat):
            for method in rng.permutation(methods).tolist():
                arms[method].append(trial(raw, seed, inner, method, dictionary) if method in variants
                                    else study.trial(raw, seed, method))
        results[seed] = {k: h.combine(v) for k, v in arms.items()}
    summary = gate(results, baseline, variants) if inner else {m: h.summary(results, m) for m in methods}
    return dict(inner=inner, sources=sources, archive=h.SHA, repeats=repeat,
                results=results, summary=summary, selection=selection)


def main(generation, method, files):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inner", action="store_true")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(json.dumps(run(sys.stdin.buffer.read(), args.inner, generation, method.VARIANTS,
                             method.dictionary, files), allow_nan=False, separators=(",", ":")))
