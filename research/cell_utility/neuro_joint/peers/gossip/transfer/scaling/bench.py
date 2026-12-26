"""Platform-dependent single-thread measurements and deterministic stress cases."""
import json
import os
import platform
import sys
from time import perf_counter, process_time
import tracemalloc

import numpy as np

from ..policy import load
from ..selector import K, check, decode, encode
from .optimize import fit_weights, full, grouped, summary
from .sketch import Replay, quantize, split
from .study import array, central, prepare


def generated(n):
    # Each trial has uniform slot mass and a Bernoulli target per slot.
    rng = np.random.default_rng(2412267)
    prior = np.rint(rng.uniform(.08, .92, (n, K)) * 65535) / 65535
    target = rng.uniform(.35, .65, (n, K))
    local = tuple(decode(encode(p, (t - p) / K, np.full(K, 1 / K)))
                  for p, t in zip(prior, target, strict=True))
    return local, target


def expect(prior, target):
    good = np.where(prior > .5 + 1e-12, target, np.where(prior < .5 - 1e-12, 1 - target, 0.))
    return dict(brier=float(np.mean((prior - target)**2 + target * (1 - target))),
                hit=float(np.mean(good)))


def timing(fn, repeat=3):
    samples = []
    for _ in range(repeat):
        cpu, elapsed = process_time(), perf_counter()
        value = fn()
        samples.append((process_time() - cpu, perf_counter() - elapsed))
    u, t = np.median(samples, axis=0)
    return value, dict(cpu=float(u), wall=float(t))


def peak(fn):
    tracemalloc.start()
    try:
        result = fn()
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def aggregate(local, bits, serialized, log=None):
    q = quantize(np.stack([x[0] for x in local]), bits)
    replay = Replay(len(local), bits)
    def reduce(step, rows):
        total = replay(step, rows) if serialized else rows.sum(axis=0)
        if log is not None:
            log.append(total.copy())
        return total
    groups, own = split(q, 16, reduce)
    return q, groups, own, replay


def first_peak(item, bits, log):
    # One receiver, with the all-reduce responses replayed from a fixed tape.
    # Count the receiver's split table and own-row contribution as well.
    def receiver():
        q = quantize(item[0][None, :], bits)
        groups, own = split(q, 16, lambda j, rows: log[j])
        return grouped([item], q, bits, groups, own)
    return peak(receiver)


def workload(local, target=None, run_full=True):
    n = len(local)
    output = dict(n=n, central_bytes=central(n))
    reference = None
    if target is not None:
        output["solo"] = expect(np.stack([x[0] for x in local]), target)
    if run_full:
        reference, elapsed = timing(lambda: full(local))
        stats = summary(reference, reference)
        # Reconstruct the full explicit candidate list for one receiver.
        first = lambda: fit_weights(local[0], np.ones(n - 1),
                                    np.stack([x[0] for x in local[1:]]))
        stats.update(solve=elapsed, receiver_peak=peak(first), candidate_bytes=(n - 1) * K * 8)
        if target is not None:
            stats.update(expected=expect(array(reference), target))
        output["full"] = stats
    for bits in (16, 8):
        recorded = []
        q, groups, own, replay = aggregate(local, bits, True, recorded)
        _, wire = timing(lambda: aggregate(local, bits, True))
        (q0, g0, o0, _), packed = timing(lambda: aggregate(local, bits, False))
        check(np.array_equal(q0, q) and np.array_equal(groups, g0) and
              np.array_equal(own, o0), "aggregation replay")
        results, elapsed = timing(lambda: grouped(local, q, bits, groups, own))
        if reference is None:
            stats = dict(max_gap=max(x.gap for x in results), max_steps=max(x.steps for x in results),
                         median_steps=float(np.median([x.steps for x in results])),
                         max_certificate=max(x.bound for x in results))
        else:
            stats = summary(results, reference)
        stats.update(solve=elapsed, aggregate_serialized=wire, aggregate_sum_only=packed,
                     receiver_peak=first_peak(local[0], bits, recorded), aggregate_bytes=groups.nbytes,
                     traffic=replay.report())
        if target is not None:
            stats.update(expected=expect(array(results), target))
        output[f"g16_u{bits}"] = stats
    return output


def minority():
    # Four nuisance coordinates produce sixteen equally dispersed binary groups.
    # Only coordinate 4 has validation mass. All but one group cancel there.
    p = np.zeros((32, K))
    p[:, :4] = (np.arange(32)[:, None] >> np.arange(1, 5)) & 1
    p[:, 4] = np.tile([.25, .75], 16)
    p[1, 4] = .5
    p = np.rint(p * 65535) / 65535
    b = np.eye(K)[4]
    local = tuple((row, (1 - row) * b, b) for row in p)
    q, groups, own, _ = aggregate(local, 16, False)
    exact = full(local)[1]
    limited = grouped(local, q, 16, groups, own)[1]
    check(exact.value - limited.value > .18 and limited.value == 0, "lost signal example")
    return dict(groups=len(groups), receiver_prior=float(p[1, 4]),
                full_prediction=float(exact.prior[4]), grouped_prediction=float(limited.prior[4]),
                full_gain=exact.value, grouped_gain=limited.value, certificate=limited.bound)


def run(repo):
    for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
        check(os.environ.get(key) == "1", "benchmark requires single-thread kernels")
    training, _ = load(repo, "fit")
    actual = prepare(training, 4, 4, 1)
    del training
    results = dict(machine=platform.machine(), python=platform.python_version(),
                   numpy=np.__version__, median_runs=3, time_unit="seconds",
                   memory_unit="bytes", minority=minority(), fixed48=workload(actual.local))
    results["synthetic"] = [workload(*generated(n), run_full=n <= 192)
                            for n in (12, 48, 192, 768)]
    return results


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), sort_keys=True, indent=2, allow_nan=False))
