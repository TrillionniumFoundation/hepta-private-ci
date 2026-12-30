"""Isolate two-neuron NumPy dispatch cost with a math-library scalar replay.

The scalar transducer recomputes the same two continuous boundaries at every
nonempty event. No memo table or lookup of previous task outputs is used.
"""
import json
import math
from fractions import Fraction
from pathlib import Path
import statistics
import time

import numpy as np
from threadpoolctl import threadpool_info

from . import streaming_cost as bench
from . import refresh as memory
from .scale_replay import require


def coefficients():
    d1 = Fraction(5, 9)
    d2 = (1 + 4 * d1) / 9
    s = Fraction(2, 3)
    r = (3 * d2 - s * d1) / (3 - s)
    j, k = 2 * (d2 - r), 1 + 2 * (1 - d2)
    w = 3 * j / 5
    u = (j + 6 * w) / 5
    b = (k / 2 + u - w) / 3
    return float((k / 4 - b - u) / b), float(u / b), float(w / b)


A, U, W = coefficients()


def boundary(x):
    # Exact channel decomposition on x <= -8 or x >= 24 for valid nonzero cues.
    if x <= -8:
        call, put, hit = 0.0, 1.0, 1 - 0.375 * math.exp(2 * x)
    elif x >= 24:
        z = math.exp(-x)
        gap = -math.expm1(-x)
        value = gap * gap * (A * (2 + z) + U * (3 + 2 * z + z * z))
        value += W * (x * z**4 - gap)
        call = min(1.0, max(0.0, value))
        put = (1 + 3 * x) * math.exp(-3 * x)
        hit = (0.625 + 0.5 * x) * z * z
    else:
        raise ValueError("unreachable endpoint")
    rate = 0.5 + hit
    steady = 0.5 / rate
    mean = (3 * call + 9 * put + 4 * steady * hit) / 16
    db = math.exp(-0.15)
    off = (rate - 0.75) * 0.2
    g = 0.1875 * hit * 0.2 * db * (-math.expm1(-off) / off)
    return db * 0.5 + g * (0.5 - steady) - math.expm1(-0.15) * mean


def pulse(cue):
    if not memory.finite(cue) or (cue != 0 and not 0.25 <= abs(cue) <= 1):
        raise ValueError("cue contract")
    if cue == 0:
        return 0.0
    q = 192 * (boundary(8 - 64 * cue) - boundary(8 + 64 * cue))
    if not math.isfinite(q) or not 9.9 <= abs(q) <= 192 or q * cue <= 0:
        raise ArithmeticError("pulse")
    return q


def step(m, cue, dt=0.2):
    memory.read(m)
    if not memory.finite(dt) or not 0.05 <= dt <= 0.2:
        raise ValueError("elapsed-time contract")
    q = pulse(cue)
    if abs(m) > 0.2 and m * q < 0:
        raise memory.Conflict("opposing cue")
    new = memory.transition(m, q, dt)
    memory.read(new)
    return new


class Scalar:
    def __init__(self, batch):
        self.state = np.zeros(batch, dtype=np.float64)

    def step(self, x):
        for i, v in enumerate(x[:, 0]):
            self.state[i] = step(float(self.state[i]), float(v))
        return self.state


def timed(name, events, weights):
    if name != "scalar":
        return bench.trial(name, events, weights)
    b, t = events.shape[:2]
    out = np.empty((b, t), dtype=np.float64)
    t0 = time.perf_counter_ns()
    c0 = time.process_time_ns()
    model = Scalar(b)
    for i in range(t):
        out[:, i] = model.step(events[:, i])
    cpu = time.process_time_ns() - c0
    return out, time.perf_counter_ns() - t0, cpu, model.state.nbytes


def run(events):
    names = ("refresh", "scalar", "causal_kv", "uniform_fold")
    w = bench.weights()
    for name in names:
        timed(name, events[:, :12], w)
    n = events.shape[0] * events.shape[1]
    raw = {name: [] for name in names}
    outputs = {}
    for j in range(len(names)):
        for name in names[j:] + names[:j]:
            scores, wall, cpu, size = timed(name, events, w)
            if name in outputs:
                require(np.array_equal(outputs[name], scores), "unstable scores")
            outputs[name] = scores
            raw[name].append((wall, cpu))
    labels, _ = bench.panels.labels_and_mask(events)
    results = {
        name: dict(raw_ns=raw[name],
                   median_wall_us_per_event=statistics.median(v[0] for v in raw[name]) / (1000 * n),
                   correct=int(np.sum(bench.decisions(out) == labels)))
        for name, out in outputs.items()
    }
    maximum = float(np.max(np.abs(outputs["scalar"] - outputs["refresh"])))
    require(maximum < 1e-12, "state error")
    return dict(models=results, max_state_difference=maximum, events=n,
                input_sha256=bench.hashlib.sha256(events).hexdigest())


if __name__ == "__main__":
    require(all(x["num_threads"] == 1 for x in threadpool_info()), "threads")
    grid = [0.0] + [s * j / 1024 for j in range(256, 1025) for s in (-1, 1)]
    err = max(abs(pulse(u) - memory.pulse(u)) for u in grid)
    require(err < 1e-12, "pulse discrepancy")
    sparse = bench.panels.prolonged()
    full = sparse.copy()
    full[:, :, 0] = sparse[:, :1, 0]
    print(json.dumps(dict(
        sources={p.name: bench.hashlib.sha256(p.read_bytes()).hexdigest() for p in
                 map(Path, (__file__, bench.__file__, memory.__file__))},
        pulse_count=len(grid), max_pulse_err=err,
        sparse=run(sparse), repeated=run(full)), indent=2, allow_nan=False))
