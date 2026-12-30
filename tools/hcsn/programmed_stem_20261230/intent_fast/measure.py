"""Warmed CPU, identical validation queries, and separately identical score matrices."""
import argparse
import ctypes as ct
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time
import tracemalloc

sys.dont_write_bytecode = True
import numpy as np

import fast
from fast import HERE, MODEL, TASKS, drive, select, kernel
from check import validation, sources, check, digest
from benchmark import static_batch, hia_stream
from online import IntentStream
from intent_control.transformer import transformer, parameters


def text_strict(text):
    return fast.ExactStream().feed_scores(drive(text, MODEL)).result()


def text_original(text):
    return IntentStream().feed_text(text).finish().result()


def text_model(fn):
    def apply(text):
        return fast._report(fn(drive(text, MODEL)), 0)
    return apply


NUMERIC = {"online_hia": hia_stream, "fast_hia": fast.scores, "exact_hia": fast.exact_scores,
           "static_c": fast.static_scores, "static_numpy": static_batch, "transformer": transformer}
TEXT = {"online_hia": text_original, "fast_hia": fast.route, "exact_hia": text_strict,
        "static_c": text_model(fast.static_scores), "static_numpy": text_model(static_batch),
        "transformer": text_model(transformer)}


def evaluate(fn, sample):
    begin = time.perf_counter_ns()
    answer = fn(sample)
    return time.perf_counter_ns()-begin, answer


def peak(fn, x):
    tracemalloc.start()
    start = tracemalloc.get_traced_memory()[0]
    tracemalloc.reset_peak()
    fn(x)
    used = tracemalloc.get_traced_memory()[1]-start
    tracemalloc.stop()
    return used


def percentile(a):
    return {"median_ns": int(statistics.median(a)),
            "p95_ns": int(np.quantile(a, .95, method="higher"))}


def timed(samples, fns, raw, labels, expected):
    names = list(fns)
    for f in fns.values():
        f(samples[0])
    durations = {k: [] for k in names}
    totals = {k: [] for k in names}
    decision = {k: [] for k in names}
    hia = {k: 0 for k in names}
    for r in range(3):
        elapsed = {k: 0 for k in names}
        for i, sample in enumerate(samples):
            offset = (i+r) % len(names)
            for name in names[offset:]+names[:offset]:
                t, y = evaluate(fns[name], sample)
                durations[name].append(t)
                elapsed[name] += t
                if raw:
                    check(y["authority"] == "DENY_ALL" and y["executed"] is False, "permission")
                    idx = TASKS.index(y["intent"]) if y["intent"] else -1
                    hia[name] += y["hia_theta_calls"]
                else:
                    idx = select(y)
                if not r:
                    decision[name].append(idx)
                else:
                    check(decision[name][i] == idx, "inconsistent repetition")
        for k in names:
            totals[k].append(elapsed[k])
    report = {}
    for k in names:
        arm = "transformer" if k == "transformer" else ("flat" if k.startswith("static") else "hia48")
        pred = digest(np.asarray(decision[k], dtype="i1").tobytes())
        check(pred == expected["arms"][arm]["predicted_sha256"], "decision fingerprint")
        if raw:
            check(hia[k] == (3*expected["calls"] if arm == "hia48" else 0), "HIA ledger")
        report[k] = {**percentile(durations[k]), "total_ns": totals[k],
                     "median_ns_per_700": int(statistics.median(totals[k])),
                     "correct": sum(int(a == b) for a, b in zip(labels, decision[k])),
                     "predicted_sha256": pred}
        if raw:
            report[k]["native_calls_per_700"] = hia[k]//3
    return report


def allocation(x, fns):
    return {k: [peak(f, x) for _ in range(2)] for k, f in fns.items()}


def benchmark(root):
    start = time.perf_counter_ns()
    k = kernel()
    startup = time.perf_counter_ns()-start
    rows = validation(root)
    expected = json.loads((fast.ROOT/"intent/RESULTS.json").read_bytes())
    queries, labels = zip(*rows)
    xs = [drive(t, MODEL) for t in queries]
    numeric = timed(xs, NUMERIC, False, labels, expected)
    text = timed(queries, TEXT, True, labels, expected)
    middle = sorted(range(len(xs)), key=lambda j: len(xs[j]))[len(xs)//2]
    representative = {"n": len(xs[middle]), "numeric_bytes": allocation(xs[middle], NUMERIC),
                      "text_bytes": allocation(queries[middle], TEXT)}
    # Artificial integer evidence with no validation sentences concatenated.
    i, j = np.indices((512, 7))
    x = ((13*i+17*j+i*j) % 17).astype(float)*((3*i+11*j)%7 < 2)
    trial = {name: [] for name in NUMERIC}
    for r in range(5):
        names = list(NUMERIC)
        for name in names[r:]+names[:r]:
            trial[name].append(evaluate(NUMERIC[name], x)[0])
    long = {name: {**percentile(ns), "ns": ns} for name, ns in trial.items()}
    mem = allocation(x, NUMERIC)
    for name in NUMERIC:
        long[name]["traced_bytes"] = mem[name]
    return {"source": sources("check.py", "measure.py"), "stream_profile": k.identity,
            "plan": k.plan_sha, "environment": {
                "compiler": subprocess.check_output(["cc", "--version"], text=True).splitlines()[0],
                "flags": list(fast.CC[1:]), "os": platform.system(), "cpu": platform.machine(),
                "openblas_threads": os.getenv("OPENBLAS_NUM_THREADS"),
                "python": platform.python_version(), "numpy": np.__version__},
            "first_kernel_build_load_ns": startup, "real_rows": len(xs), "real_tokens": sum(map(len, xs)),
            "passes": 3, "numeric": numeric, "text": text, "representative_memory": representative,
            "synthetic_512": long, "accounting_bytes": {
                "plan": ct.sizeof(fast._Plan), "state": ct.sizeof(fast._State),
                "output": 7*8, "exact_trace_max": 16*406*8, "static_native_peak_and_sum": 2*7*8,
                "transformer_parameters": sum(t.nbytes for t in parameters().values()),
                "transformer_attention_512": 3*512*512*8, "input_512": x.nbytes}}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data", type=Path)
    p.add_argument("--save", type=Path)
    args = p.parse_args()
    report = benchmark(args.data)
    encoded = json.dumps(report, allow_nan=False, indent=2, sort_keys=True)+"\n"
    if args.save:
        with args.save.open("x") as f:
            f.write(encoded)
    else:
        print(encoded, end="")
