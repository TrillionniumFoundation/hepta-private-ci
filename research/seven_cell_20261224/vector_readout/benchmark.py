"""Same native arithmetic, batched versus scalar calls; no training claim."""
import argparse
import ctypes as ct
import json
from pathlib import Path
import platform
import random
import statistics
import time

from adapter import Q, WEIGHT_OFFSET, Readout, pack_words


def measure(fn, repeats):
    fn()
    samples = []
    for _ in range(7):
        start = time.perf_counter_ns()
        for _ in range(repeats):
            fn()
        samples.append((time.perf_counter_ns() - start) / repeats / 1e6)
    return {"median_ms": statistics.median(samples), "min_ms": min(samples),
            "samples_ms": samples, "repeats_per_sample": repeats}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rng = random.Random(20261225)
    r, d, h = 256, 12, 7
    weights = [[rng.randint(-Q // 4, Q // 4) for _ in range(d)] + [Q // 2]
               for _ in range(h)]
    rows = [[rng.randint(-Q, Q) for _ in range(d)] for _ in range(r)]
    reader = Readout(args.image)
    expected = reader.scores(weights, rows)
    wr = pack_words([v + WEIGHT_OFFSET for head in weights for v in head])
    xr = pack_words([v + Q for row in rows for v in row])
    wbuf, xbuf = ct.create_string_buffer(wr), ct.create_string_buffer(xr)
    ybuf, sbuf = ct.create_string_buffer(r * h * 8), ct.create_string_buffer(r * h * 8)
    batch_args = (r, d, h, wbuf, len(wr), xbuf, len(xr), ybuf, len(ybuf))
    scalar_args = [(1, d, 1, ct.byref(wbuf, j * (d + 1) * 8), (d + 1) * 8,
                    ct.byref(xbuf, i * d * 8), d * 8,
                    ct.byref(sbuf, (i * h + j) * 8), 8)
                   for i in range(r) for j in range(h)]

    def native_batch():
        if reader._call(*batch_args):
            raise RuntimeError("batch rejected")

    def native_scalar():
        status = 0
        for call in scalar_args:
            status |= reader._call(*call)
        if status:
            raise RuntimeError("scalar rejected")

    def host_scalar():
        return [[reader.scores([head], [row])[0][0] for head in weights] for row in rows]

    native_batch()
    native_scalar()
    assert ybuf.raw == sbuf.raw == pack_words([v for row in expected for v in row])
    assert host_scalar() == expected
    results = {"schema": "hepta.vector-readout.benchmark.v1", "shape": [r, d, h],
               "seed": 20261225, "python": platform.python_version(),
               "machine": platform.machine(), "native_sha256": reader.image_sha256,
               "native_equal_outputs": r * h, "scalar_calls": r * h, "batch_calls": 1,
               "cached_batch": measure(native_batch, 100),
               "cached_scalar": measure(native_scalar, 3),
               "host_batch": measure(lambda: reader.scores(weights, rows), 10),
               "host_scalar": measure(host_scalar, 1)}
    import numpy as np
    xf = np.asarray(rows, dtype=np.float64) / Q
    wf = np.asarray(weights, dtype=np.float64) / Q
    floating = lambda: np.clip(xf @ wf[:, :-1].T + wf[:, -1], 0, 1)
    delta = np.max(np.abs(floating() - np.asarray(expected) / Q))
    results["numpy"] = {"version": np.__version__, **measure(floating, 100),
                        "max_probability_difference": float(delta)}
    for layer in ("cached", "host"):
        results[layer + "_scalar_over_batch"] = (
            results[layer + "_scalar"]["median_ms"] / results[layer + "_batch"]["median_ms"])
    results["scope"] = ("One CPU microbenchmark, identical frozen matrices. Cached excludes packing; "
                        "host includes validation/copies/guards/output conversion. NumPy is a strong "
                        "floating baseline, not an exact tie oracle. No stem, learner, IO or product latency.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results))


if __name__ == "__main__":
    main()
