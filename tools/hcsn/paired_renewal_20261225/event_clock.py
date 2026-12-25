"""Event-mass clock on the same complete recordings, conserving coincident spikes."""

import gzip
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time

import h5py
import numpy as np

from spike_bins import ARCHIVES


def split(times, units):
    if not 0 < len(times) == len(units) or not np.isfinite(times).all():
        raise ValueError("empty recording or invalid event times")
    order = times.argsort(kind="stable")
    t = times[order]
    u = units[order].astype(np.int64) // 10
    if min(u) < 0 or max(u) >= 70:
        raise ValueError("unit")
    n = len(t)
    # Partial sums at 15 interior quantiles. Integrate all tied channels proportionally.
    edges = n * np.arange(1, 16) / 16
    cut = t[edges.astype(np.int64)]
    lo, hi = t.searchsorted(cut, "left"), t.searchsorted(cut, "right")
    base = np.bincount(
        np.searchsorted(lo, np.arange(n), side="right") * 70 + u, minlength=1120
    )
    cdf = base.reshape(16, 70).cumsum(0).astype(np.float64)
    for j, (a, b, q) in enumerate(zip(lo, hi, edges, strict=True)):
        cdf[j] += ((q - a) / (b - a)) * np.bincount(u[a:b], minlength=70)
    return np.diff(cdf, axis=0, prepend=np.zeros((1, 70)))


def build(root):
    t0 = time.perf_counter()
    arrays = {}
    log = {}
    for name, digest in ARCHIVES.items():
        path = root / ("shd_" + name + ".h5.gz")
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError("archive mismatch")
        with tempfile.NamedTemporaryFile(dir=root) as temp, gzip.open(path, "rb") as g:
            shutil.copyfileobj(g, temp, length=1 << 20)
            temp.flush()
            with h5py.File(temp.name, "r") as data:
                label = data["labels"][:].astype(np.int64)
                speaker = data["extra/speaker"][:].astype(np.int64)
                counts = np.empty((len(label), 16, 70), dtype=np.float64)
                row_error, col_error = 0.0, 0.0
                invariance = 0
                for start in range(0, len(label), 256):
                    batch = slice(start, start + 256)
                    for j, (t, u) in enumerate(
                        zip(
                            data["spikes/times"][batch],
                            data["spikes/units"][batch],
                            strict=True,
                        )
                    ):
                        x = split(t, u)
                        if j % 32 == 0:
                            tnew = np.expm1(t.astype(np.float64))
                            if not np.array_equal(x, split(tnew[::-1], u[::-1])):
                                raise ValueError("retiming or event permutation")
                            invariance += 1
                        mass = np.bincount(u.astype(np.int64) // 10, minlength=70)
                        col_error = max(col_error, float(abs(x.sum(0) - mass).max()))
                        row_error = max(
                            row_error, float(abs(x.sum(1) - len(t) / 16).max())
                        )
                        counts[start + j] = x
        if counts.min() < 0 or max(row_error, col_error) > 1e-9:
            raise ValueError("mass conservation")
        summary = dict(
            samples=len(label),
            events=round(float(counts.sum())),
            max_channel_error=col_error,
            max_interval_error=row_error,
            invariance=invariance,
        )
        for key, values in [("x", counts), ("y", label), ("speaker", speaker)]:
            arrays[name + "_" + key] = values
            summary[dict(x="count", y="labels", speaker="speaker")[key] + "_sha256"] = (
                hashlib.sha256(values.tobytes()).hexdigest()
            )
        log[name] = summary
    np.savez(root / "mass.npz", **arrays)
    log["preparation"] = time.perf_counter() - t0
    return log


if __name__ == "__main__":
    print(json.dumps(build(Path(sys.argv[1])), indent=2, allow_nan=False))
