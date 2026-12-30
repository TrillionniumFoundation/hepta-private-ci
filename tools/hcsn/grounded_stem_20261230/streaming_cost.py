"""Streaming CPU resource comparison. No model may see a future event.
Execute with OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 as a package module.
"""
import gc
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import time
import tracemalloc

import numpy as np
from threadpoolctl import threadpool_info

from . import causal_transformer as original
from . import causal_pairs as panels
from . import refresh
from .scale_replay import require

NAMES = ("trit", "refresh", "causal_kv", "uniform_kv", "uniform_fold")
REPEATS = 5


class Trit:
    def __init__(self, batch):
        self.state = np.zeros(batch, dtype=np.int8)

    def step(self, x):
        for i, v in enumerate(x[:, 0]):
            if v != 0:
                self.state[i] = 1 if v > 0 else -1
        return self.state

    def bytes(self):
        return self.state.nbytes


class Refresh:
    def __init__(self, batch):
        self.state = np.zeros(batch, dtype=np.float64)

    def step(self, x):
        for i, v in enumerate(x[:, 0]):
            self.state[i] = refresh.step(float(self.state[i]), float(v))
        return self.state

    def bytes(self):
        return self.state.nbytes


class Causal:
    """QKV from the actual direct matrices. Cache rows are never recomputed."""
    def __init__(self, batch, length, name, weights):
        self.w = weights
        self.fold = name == "uniform_fold"
        self.position = 0
        if self.fold:
            require(not np.any(self.w["query"]), "fold requires uniform attention")
            require(np.array_equal(self.w["value"], np.eye(original.D)), "V")
            require(not np.any(self.w["project"][:, 2:]), "unprojected V columns")
            self.sums = np.zeros((batch, 2), dtype=np.float64)
        else:
            self.keys = np.empty((batch, length, original.D), dtype="<f4")
            self.values = np.empty_like(self.keys)

    def step(self, event):
        w, t = self.w, self.position
        x = event @ w["input"].T + w["bias"]
        x[:, 70] = np.sin(np.float32(t))
        x[:, 71] = -x[:, 70]
        u = original.norm(x)
        self.position += 1
        if self.fold:
            self.sums += u[:, :2]
            mean = (self.sums / self.position).astype("<f4")
            y = x + mean @ w["project"][:, :2].T
        else:
            q = u @ w["query"].T
            self.keys[:, t] = u @ w["key"].T
            self.values[:, t] = u @ w["value"].T
            logits = (self.keys[:, :t + 1] @ q[:, :, None])[:, :, 0]
            logits /= np.float32(math.sqrt(original.D))
            logits -= logits.max(1, keepdims=True)
            a = np.exp(logits, out=logits)
            a /= a.sum(1, keepdims=True)
            context = (a[:, None, :] @ self.values[:, :t + 1])[:, 0, :]
            y = x + context @ w["project"].T
        hidden = np.maximum(original.norm(y) @ w["ff1"].T + w["ff1_bias"], 0)
        return original.norm(y + hidden @ w["ff2"].T) @ w["readout"]

    def bytes(self):
        return self.sums.nbytes if self.fold else self.keys.nbytes + self.values.nbytes


def make(name, b, t, w):
    if name == "trit":
        return Trit(b)
    if name == "refresh":
        return Refresh(b)
    return Causal(b, t, name, w[name])


def weights():
    standard = original.direct()
    uniform = original.direct()
    uniform["query"].fill(0)
    return dict(causal_kv=standard, uniform_kv=uniform, uniform_fold=uniform)


def trial(name, events, w):
    b, t = events.shape[:2]
    scores = np.empty((b, t), dtype=np.float64)
    elapsed0 = time.perf_counter_ns()
    cpu0 = time.process_time_ns()
    model = make(name, b, t, w)
    for i in range(t):
        scores[:, i] = model.step(events[:, i])
    cpu = time.process_time_ns() - cpu0
    elapsed = time.perf_counter_ns() - elapsed0
    return scores, elapsed, cpu, model.bytes()


def allocation_probe(name, events, w):
    # No allocation tracing in timed trials. Excludes input, weights and
    # historical scores. Native allocations outside tracemalloc may be absent.
    b, t = events.shape[:2]
    gc.collect()
    tracemalloc.start()
    try:
        model = make(name, b, t, w)
        for i in range(t):
            last = model.step(events[:, i])
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    require(len(last) == b, "incomplete probe")
    return peak


def decisions(a):
    return np.where(a > 0.2, 1, np.where(a < -0.2, -1, 0))


def compare(events, w, probe=False):
    b, t = events.shape[:2]
    for name in NAMES:
        trial(name, events[:, :min(t, 12)], w)
    samples = {name: [] for name in NAMES}
    reference = {}
    data = {}
    gc.collect()
    for j in range(REPEATS):
        order = NAMES[j:] + NAMES[:j]
        for name in order:
            out, wall, cpu, nbytes = trial(name, events, w)
            if j == 0:
                reference[name] = out
                data[name] = dict(state_array_bytes=nbytes)
            require(np.array_equal(reference[name], out), "non-reproducible scores")
            samples[name].append((wall, cpu))
    results = {}
    expected, dedup = panels.labels_and_mask(events)
    for name in NAMES:
        scores = reference[name]
        correct = decisions(scores) == expected
        failed = np.flatnonzero(np.any(~correct, axis=0))
        wall = [item[0] for item in samples[name]]
        cpu = [item[1] for item in samples[name]]
        record = dict(
            **data[name], wall_ns=wall, process_ns=cpu,
            median_wall_us_per_event=statistics.median(wall) / (b * t * 1000),
            median_process_us_per_event=statistics.median(cpu) / (b * t * 1000),
            raw_correct=int(correct.sum()), scored_correct=int((correct & dedup).sum()),
            first_failed_horizon=int(failed[0] + 1) if len(failed) else None,
        )
        if name in ("causal_kv", "uniform_kv"):
            offline = original.forward(events, w[name])
            record["max_error_vs_offline"] = float(abs(offline - scores).max())
            record["decision_mismatches"] = int(np.sum(decisions(offline) != decisions(scores)))
            require(record["decision_mismatches"] == 0, "offline mismatch")
        if probe:
            record["traced_peak_bytes"] = allocation_probe(name, events, w)
        results[name] = record
    delta = abs(reference["uniform_kv"] - reference["uniform_fold"])
    require(np.array_equal(decisions(reference["uniform_kv"]),
                           decisions(reference["uniform_fold"])), "fold mismatch")
    return dict(batch=b, length=t, events=b * t, input_sha256=hashlib.sha256(events).hexdigest(),
                pulses=int(np.count_nonzero(events[:, :, 0])), scored=int(dedup.sum()),
                uniform_fold_max_abs_error=float(delta.max()), models=results)


def main():
    libraries = threadpool_info()
    require(any(m["user_api"] == "blas" for m in libraries), "BLAS identity")
    require(all(m["num_threads"] == 1 for m in libraries), "single thread required")
    w = weights()
    short = panels.paired()
    long = panels.prolonged()
    repeated = long.copy()
    repeated[:, :, 0] = repeated[:, :1, 0]
    suites = {"paired": compare(short, w)}
    for t in (16, 64, 256, 1024, 2048):
        suites["long_" + str(t)] = compare(long[:, :t].copy(), w, probe=t == 2048)
    suites["repeated_2048"] = compare(repeated, w)
    print(json.dumps(dict(
        sources={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
                 map(Path, (__file__, original.__file__, panels.__file__, refresh.__file__))},
        numpy=np.__version__, python=platform.python_version(), machine=platform.machine(),
        blas=[{k: m.get(k) for k in ("internal_api", "num_threads", "version", "architecture")}
              for m in libraries],
        threads={k: os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS")},
        order=NAMES, repeats=REPEATS, suites=suites,
    ), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
