"""Clock choices on the same spikes, keeping tied times in the same bin."""

import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import time
import zipfile

import numpy as np
from shd_bins import download


def collect(root, name):
    import h5py

    path = download(root, name)
    with zipfile.ZipFile(path) as z:
        buf = io.BytesIO(z.read(path.stem))
    with h5py.File(buf, "r") as f:
        return [(x, y) for x, y in zip(f["spikes/times"], f["spikes/units"], strict=True)]


def quantiles(samples):
    # All stored times are nonnegative binary16. Count distinct values exactly.
    hist = np.zeros(65536, dtype=np.int64)
    for t, _ in samples:
        if t.dtype != np.float16 or not np.isfinite(t).all() or t.min() < 0:
            raise ValueError("expected nonnegative half seconds")
        v, n = np.unique(t, return_counts=True)
        hist[v.view(np.uint16)] += n
    times = np.nonzero(hist)[0].astype(np.uint16)
    c = hist[times].cumsum()
    return times.view(np.float16)[np.searchsorted(8 * c, c[-1] * np.arange(1, 8))].astype(float)


def clock_index(t, edges):
    fixed = np.searchsorted(edges, t.astype(float), side="left")
    _, inverse, n = np.unique(t, return_counts=True, return_inverse=True)
    mid = 2 * n.cumsum() - n
    relative = (4 * mid // len(t))[inverse]
    return fixed, relative


def split(samples, edges, reference):
    blocks = []
    for (t, u), before in zip(samples, reference, strict=True):
        channel = u.astype(np.int64) // 10
        pair = np.stack(
            [
                np.bincount(70 * q + channel, minlength=560).reshape(8, 70)
                for q in clock_index(t, edges)
            ]
        )
        if pair.max() >= 65536 or not np.all(pair.sum(1) == before.sum(0)):
            raise ArithmeticError("a frequency count changed")
        blocks.append(pair.astype(np.uint16))
    return np.stack(blocks, axis=1)


def make(root):
    tick = time.process_time
    start = tick()
    data = collect(root, "train")
    edges = quantiles(data)
    if not (np.diff(edges) > 0).all():
        raise ValueError("coincident quantiles")
    info = {"edges": edges.tolist()}
    with np.load(root / "bins.npz", allow_pickle=False) as f:
        A = split(data, edges, f["arr_0"])
        del data
        B = split(collect(root, "test"), edges, f["arr_3"])
    info["cpu"] = tick() - start
    for name, a, b in zip(("quantiles", "relative"), A, B, strict=True):
        info[name] = {
            "counts": [x.sum((0, 2)).tolist() for x in (a, b)],
            "digest": [sha256(x.tobytes()).hexdigest() for x in (a, b)],
        }
        np.savez(root / (name + ".npz"), a, b)
    print(json.dumps(info, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    make(ap.parse_args().root)
