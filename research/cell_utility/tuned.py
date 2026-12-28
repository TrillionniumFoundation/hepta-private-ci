"""Training-only matched learning-rate selection for the HYBRID experiment."""

from contextlib import contextmanager
import hashlib
import io
import json
from pathlib import Path
import sys
from time import perf_counter_ns
import zipfile

import numpy as np
from threadpoolctl import threadpool_limits

import hybrid as h

HYBRID = "6ea0ddbadd9b8afe32cf764706883035c7be7ea2f1d113b7a57708f040ee4c2e"
METHODS = ("bp", "variable_projection")
GRID = (.005, .01, .02, .04, .08)
INNER = (13, 31, 53, 73, 103)
DEFAULT = .02
GOALS = ("98", "95_fit")


@contextmanager
def rate(value):
    """The original training kernel has a module-level scalar. Run sequentially."""
    previous = h.LR
    try:
        h.LR = value
        yield
    finally:
        h.LR = previous


def split(x, labels):
    # Preserve the 40 original little-endian binary32 values as one group.
    def held_out(row):
        key = hashlib.sha256(b"hepta-hybrid-rate-v1/" + row.astype("<f4").tobytes())
        return int.from_bytes(key.digest()[:8], "big") % 5 == 0

    valid = np.array([held_out(row) for row in x])
    if not valid.any() or valid.all():
        raise ValueError("empty split")
    train = x[~valid]
    mean, scale = train.mean(axis=0), train.std(axis=0)
    scale[scale < 1e-10] = 1.
    data = (h.augment((train-mean)/scale), np.eye(10)[labels[~valid]],
            h.augment((x[valid]-mean)/scale), labels[valid])
    return data, dict(train=len(train), validation=int(valid.sum()),
                      split_sha256=hashlib.sha256(valid.tobytes()).hexdigest())


def inner_data(raw):
    if hashlib.sha256(raw).hexdigest() != h.SHA:
        raise ValueError("different archive")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        values = archive.read("inputs/fit_inputs.bin")
    return split(*h.fixture(values, 5999))


def rank_key(trials, lr):
    """Penalize misses before comparing time in updates. Never rank by wall time."""
    attained = [t["first_step"][key] for t in trials for key in GOALS]
    return (attained.count(None),
            sum(max(h.CHECKPOINTS)+1 if step is None else step for step in attained),
            -float(np.mean([t["trace"][-1]["dev_accuracy"] for t in trials])),
            float(np.mean([t["trace"][-1]["dev_mse"] for t in trials])), lr)


def screen(raw):
    start = perf_counter_ns()
    data, inventory = inner_data(raw)
    common_ms = (perf_counter_ns()-start)/1e6
    trials = {method: {lr: [] for lr in GRID} for method in METHODS}
    rng = np.random.default_rng(20261224)
    for seed in INNER:
        order = [(m, lr) for m in METHODS for lr in GRID]
        rng.shuffle(order)
        for method, lr in order:
            start = perf_counter_ns()
            with rate(lr):
                *trace, work = h.train(data, seed, method)
            first = {}
            for goal in GOALS:
                idx = h.first(trace, h.TARGETS[goal])
                first[goal] = None if idx is None else trace[idx]["step"]
            trials[method][lr].append(dict(seed=seed, first_step=first, trace=trace,
                                           state=work["state"], ms=(perf_counter_ns()-start)/1e6))
    selection = {}
    for method, by_rate in trials.items():
        start = perf_counter_ns()
        ranks = {lr: rank_key(records, lr) for lr, records in by_rate.items()}
        winner = min(ranks, key=ranks.get)
        search_ms = sum(t["ms"] for records in by_rate.values() for t in records)
        selection[method] = dict(lr=winner, ranks=ranks, trials=by_rate,
                                 cost_ms=common_ms+search_ms+(perf_counter_ns()-start)/1e6)
    return dict(**inventory, common_ms=common_ms, arms=selection)


def refit(raw, selected):
    """All candidates are fixed by training-only scores before h.timed reads development."""
    settings = [(m, lr) for m in METHODS for lr in sorted({DEFAULT, selected[m]})]
    results = {}
    for seed in h.SEEDS:
        rng = np.random.default_rng(10000+seed)
        trials = {key: [] for key in settings}
        for _ in range(h.REPEATS):
            order = settings.copy()
            rng.shuffle(order)
            for method, lr in order:
                with rate(lr):
                    trials[method, lr].append(h.timed(raw, seed, method))
        combined = {key: h.combine(records) for key, records in trials.items()}
        results[seed] = {m: {str(lr): v for (name, lr), v in combined.items() if name == m}
                         for m in METHODS}
    return results


def first_time(result, goal):
    i = result["first"][goal]
    return None if i is None else float(np.median(result["trace"][i]["total_ms"]))


def aggregate(results, rates, costs):
    out = {}
    for m in METHODS:
        runs = {s: result[m][str(rates[m])] for s, result in results.items()}
        last = [r["trace"][-1] for r in runs.values()]
        goals = {}
        for goal in GOALS:
            values = {s: first_time(r, goal) for s, r in runs.items()}
            hits = [x for x in values.values() if x is not None]
            spent = sum(t if t is not None else float(np.median(runs[s]["trace"][-1]["total_ms"]))
                        for s, t in values.items())
            goals[goal] = dict(
                passed=len(hits), missed=[s for s, t in values.items() if t is None],
                times_ms=values, median_ms=float(np.median(hits)) if hits else None,
                cost_per_success_ms=(costs[m]+spent)/len(hits) if hits else None)
        out[m] = dict(lr=rates[m], tuning_ms=costs[m], thresholds=goals,
                      mean_accuracy=float(np.mean([s["dev_accuracy"] for s in last])),
                      mean_fit=float(np.mean([s["fit"] for s in last])),
                      median_full_ms=float(np.median([np.median(s["total_ms"]) for s in last])))
    pairs = {}
    for goal in GOALS:
        left, right = (out[m]["thresholds"][goal]["times_ms"] for m in METHODS)
        keys = [k for k in results if left[k] is not None and right[k] is not None]
        ratios = {}
        for amortization in (None, 1, 5):
            ca, cb = [costs[m]/amortization if amortization else 0 for m in METHODS]
            pairs_lr = [(left[k]+ca)/(right[k]+cb) for k in keys]
            ratios["fit_only" if amortization is None else f"over_{amortization}"] = (
                float(np.median(pairs_lr)) if keys else None)
        pairs[goal] = dict(paired=len(keys), bp_over_profiled=ratios)
    return dict(methods=out, paired=pairs)


def run(raw):
    if hashlib.sha256(Path(h.__file__).read_bytes()).hexdigest() != HYBRID:
        raise ValueError("different training implementation")
    screening = screen(raw)
    selected = {m: screening["arms"][m]["lr"] for m in METHODS}
    costs = {m: screening["arms"][m]["cost_ms"] for m in METHODS}
    results = refit(raw, selected)
    baseline = aggregate(results, dict.fromkeys(METHODS, DEFAULT), dict.fromkeys(METHODS, 0.))
    return dict(source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                hybrid=HYBRID, archive=h.SHA, grid=GRID, repeats=h.REPEATS,
                numpy=np.__version__, blas_threads=1, goals={k: h.TARGETS[k] for k in GOALS},
                inner=screening, selected=selected, runs=results,
                baseline=baseline, tuned=aggregate(results, selected, costs))


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        data = sys.stdin.buffer.read() if sys.argv[1:] == ["-"] else h.ARCHIVE.read_bytes()
        print(json.dumps(run(data), separators=(",", ":"), allow_nan=False))
