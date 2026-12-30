"""Same prepared numeric inputs, warm allocators. Never executes or dispatches an intent."""
import argparse
import json
import os
import platform
from pathlib import Path
import statistics
import sys
import time
import tracemalloc

sys.dont_write_bytecode = True
import numpy as np

from verify import HERE, ROOT, MODEL, IntentStream, FlatStream, check, same, drive, select
from verify import synthetic, read_validation, digest, _identity
from intent_control.transformer import transformer, parameters


def hia_stream(x):
    return IntentStream().feed_scores(x).scores()


def host_q48_diagnostic(x):
    # Isolate the Python-to-native high-limb calls. The same integer recurrence
    # uses its explicit host calculation. This path never produces a checkpoint.
    s = IntentStream()
    s.theta.backend = "q48"
    s.theta._fn = None
    s.feed_scores(x)
    check(s.theta.native_calls == 0, "unexpected native call in diagnostic")
    return s.scores()


def static_stream(x):
    return FlatStream().feed_scores(x).scores()


def static_batch(x):
    if (x.ndim != 2 or x.shape[1] != 7 or not 1 <= len(x) <= 512 or
            not np.isfinite(x).all() or x.min() < 0 or x.max() > 16):
        raise ValueError("invalid evidence")
    d = 1+MODEL["early"]*np.exp(-np.arange(len(x))/4.)
    f = (x/16)*d[:, None]
    return MODEL["peak"]*f.max(0)+MODEL["total"]*f.sum(0)


ARMS = {"hia_stream": hia_stream, "host_q48_diagnostic": host_q48_diagnostic,
        "static_stream": static_stream, "static_batch": static_batch,
        "transformer": transformer}


def audit(results):
    same(results["hia_stream"], results["host_q48_diagnostic"], "host path differs")
    same(results["static_stream"], results["static_batch"], "static implementations differ")


def once(fn, x):
    begin = time.perf_counter_ns()
    scores = fn(x)
    return time.perf_counter_ns()-begin, scores


def recorded_peak(fn, x):
    tracemalloc.start()
    before = tracemalloc.get_traced_memory()[0]
    tracemalloc.reset_peak()
    fn(x)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return peak-before


def summaries(times):
    return {"median_ns": int(statistics.median(times)),
            "p95_ns": int(np.quantile(times, .95, method="higher"))}


def sweep(x):
    values = {k: f(x) for k, f in ARMS.items()}
    audit(values)
    report = {}
    for k, f in ARMS.items():
        durations = [once(f, x)[0] for _ in range(5)]
        peaks = [recorded_peak(f, x) for _ in range(2)]
        report[k] = {**summaries(durations), "ns": durations, "traced_bytes": peaks}
    return report


def benchmark(data):
    items = [drive(query, MODEL) for query, _ in read_validation(data)]
    frozen = json.loads((ROOT/"intent/RESULTS.json").read_text())
    test = synthetic(8)
    audit({k: f(test) for k, f in ARMS.items()})
    # Interleave arms over identical observations and rotate order each pass.
    names = list(ARMS)
    durations = {k: [] for k in names}
    whole = {k: [] for k in names}
    decisions = {k: [] for k in names}
    for r in range(3):
        elapsed = {k: 0 for k in names}
        for i, x in enumerate(items):
            offset = (i+r) % len(names)
            values = {}
            for k in names[offset:]+names[:offset]:
                ns, values[k] = once(ARMS[k], x)
                durations[k].append(ns)
                elapsed[k] += ns
                if not r:
                    decisions[k].append(select(values[k]))
            audit(values)
        for k in names:
            whole[k].append(elapsed[k])
    real = {}
    for k in names:
        arm = "transformer" if k == "transformer" else ("flat" if k.startswith("static") else "hia48")
        scores_id = digest(np.array(decisions[k], dtype="i1").tobytes())
        check(scores_id == frozen["arms"][arm]["predicted_sha256"], "frozen predictions")
        real[k] = {**summaries(durations[k]), "total_ns_per_700": whole[k],
                   "median_total_ns": statistics.median(whole[k]), "predictions": scores_id,
                   "recorded_correct": frozen["arms"][arm]["correct"]}
    # Two fresh traces for one short, median and longest real input. The source
    # matrices themselves are prepared outside all traced regions.
    sorted_x = sorted(items, key=len)
    real_memory = []
    for x in (sorted_x[0], sorted_x[len(sorted_x)//2], sorted_x[-1]):
        real_memory.append({"n": len(x), "traced_bytes":
                            {k: [recorded_peak(f, x) for _ in range(2)]
                             for k, f in ARMS.items()}})
    curves = {str(n): sweep(synthetic(n)) for n in (1, 8, 32, 128, 512)}
    return {"source": {s: digest((HERE/s).read_bytes()) for s in ("online.py", "verify.py", "benchmark.py")},
            "profile": _identity().hex(), "numpy": np.__version__, "rows": len(items),
            "environment": {"python": platform.python_version(), "os": platform.system(),
                            "cpu": platform.machine(), "openblas_threads_env": os.getenv("OPENBLAS_NUM_THREADS")},
            "real_memory": real_memory, "tokens": sum(map(len, items)), "passes": 3, "real": real, "synthetic": curves,
            "accounting": {"hia_arrays": IntentStream().array_bytes,
                           "hia_snapshot": len(IntentStream().snapshot()),
                           "flat_arrays": FlatStream().total.nbytes*2,
                           "input_bytes_per_token": 56, "attention_tensor_factor_n2": 24,
                           "dense_transformer_parameters": sum(a.nbytes for a in parameters().values())}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    obj = benchmark(args.data)
    encoded = json.dumps(obj, allow_nan=False, sort_keys=True, indent=2)+"\n"
    if args.save:
        with args.save.open("x") as f:
            f.write(encoded)
    else:
        print(encoded, end="")
