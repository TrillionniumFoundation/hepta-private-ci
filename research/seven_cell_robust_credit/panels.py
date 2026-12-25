"""Produce sufficient statistics from four built-in public classification tasks.

Run with --cpu for the independent NumPy path. Default requires a CUDA device.
No network, model downloads, account identifiers or per-example outputs.
"""
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
import sklearn
from sklearn import datasets

NAMES = ("digits", "breast_cancer", "wine", "iris")
REPEATS = 32


def digest(b):
    return hashlib.sha256(b).hexdigest()


def cpu_neighbors(query, bank):
    # Bank order resolves distance ties. All squared sums fit int32.
    delta = query[:, None, :] - bank[None, :, :]
    for cost in (np.abs(delta), delta * delta):
        d = cost.sum(axis=2, dtype=np.int32)
        ids = np.argsort(d, kind="stable")[:, :7]
        yield ids, d[np.arange(len(ids)), ids[:, 6]]


def gpu_neighbors(query, bank):
    import torch

    a = torch.as_tensor(query, dtype=torch.int32, device="cuda")
    b = torch.as_tensor(bank, dtype=torch.int32, device="cuda")
    delta = a[:, None, :] - b[None, :, :]
    stride = len(bank)
    order = torch.arange(stride, device="cuda")
    for cost in (delta.abs(), delta.square()):
        d = cost.sum(2, dtype=torch.int32)
        top = torch.topk(d * stride + order, 7, largest=False, sorted=True).values
        if not top.is_cuda:
            raise RuntimeError("expected device result")
        yield (top % stride).cpu().numpy(), (top[:, 6] // stride).cpu().numpy()


def vote(y, ids):
    labels = y[ids]
    hist = np.zeros((len(ids), int(y.max()) + 1), dtype=np.int32)
    np.add.at(hist, (np.arange(len(ids))[:, None], labels), 1)
    return hist.argmax(1), hist.max(1)


def emit(x, y, seed, neighbors, *, track_disagreement=False):
    rng = np.random.default_rng(seed)
    ids = rng.permutation(len(x))
    v = x[ids][:, rng.permutation(x.shape[1])]
    y = y[ids]
    ref, a, b = (len(x) * t // 100 for t in (40, 65, 80))
    low = v[:ref].min(0)
    span = v[:ref].max(0) - low
    scaled = np.divide(v - low, span, where=span > 0, out=np.zeros_like(v))
    z = np.floor(np.clip(scaled, 0, 1) * 255 + 0.5).astype(np.int32)
    thin = z[:, :z.shape[1] // 2]
    light = neighbors(thin[ref:], thin[:ref])
    full = neighbors(z[ref:], z[:ref])
    for (ids, radius), (other, _) in zip(light, full, strict=True):
        pred, count = vote(y[:ref], ids)
        expensive, _ = vote(y[:ref], other)
        median = np.sort(radius[:a-ref])[(a-ref-1)//2]
        same = y[ids[:, 0]] == pred
        key = 4 * count + 2 * same + (radius > median)
        hit = (pred == y[ref:]).astype(np.int32)
        gain = (expensive == y[ref:]).astype(np.int32) - hit
        # A, B and C are disjoint. The fourth row is an A-only displacement.
        parts = []
        for start, stop, shift in ((ref, a, 0), (a, b, 0), (b, len(y), 0), (ref, a, 1)):
            sl = slice(start-ref, stop-ref)
            delta = np.roll(gain[sl], shift)
            table = np.zeros((32, 5 if track_disagreement else 4), dtype="<i4")
            values = np.column_stack((np.ones_like(delta), delta == 1, delta == -1, hit[sl]))
            if track_disagreement:
                values = np.column_stack((values, (pred != expensive)[sl]))
            np.add.at(table, key[sl], values)
            parts.append(table)
        yield parts


def main(cpu):
    started = time.perf_counter()
    meta = dict(sklearn=sklearn.__version__, numpy=np.__version__, cpu=cpu, sources={})
    if not cpu:
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA unavailable")
        meta.update(device=torch.cuda.get_device_name(), torch=str(torch.__version__))
    tasks = []
    for j, name in enumerate(NAMES):
        x, y = getattr(datasets, "load_" + name)(return_X_y=True)
        x = np.ascontiguousarray(x, dtype="<f8")
        y = np.ascontiguousarray(y, dtype="<i4")
        if not np.isfinite(x).all() or len(x) > 2048 or x.shape[1] > 64:
            raise ValueError("distance contract")
        meta["sources"][name] = [list(x.shape), digest(x.tobytes()+y.tobytes())]
        for i in range(REPEATS):
            tasks.append(list(emit(x, y, 648450 + 100*j + i,
                                   cpu_neighbors if cpu else gpu_neighbors)))
        print(name, len(tasks), flush=True)
    data = np.asarray(tasks, dtype="<i4").reshape(len(NAMES), REPEATS, 2, 4, 32, 4)
    meta.update(shape=data.shape, digest=digest(data.tobytes()), seconds=time.perf_counter()-started)
    if not cpu:
        meta.update(peak_device_bytes=torch.cuda.max_memory_allocated())
    np.save("counts.npy", data, allow_pickle=False)
    Path("device.json").write_text(json.dumps(meta, sort_keys=True, indent=2)+"\n")


if __name__ == "__main__":
    main("--cpu" in sys.argv)
