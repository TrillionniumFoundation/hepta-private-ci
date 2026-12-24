"""Preserve SHD release order. Convert spike times to causal non-overlapping bins."""

import argparse
import hashlib
import json
from pathlib import Path
import time
from urllib.request import urlopen
import zipfile

import numpy as np

FILES = {
    "train": "d21bf17b71bededa52cc9134717b2bfee25dc4a99a94c1807be9a3c4f9697dc4",
    "test": "f50b1d1f614ed84ff92f34aa771c33b237944722455b52ce1ccd2eac7903812c",
}


def download(root, split):
    name = "shd_" + split + ".h5.zip"
    path = root / name
    if not path.is_file():
        with urlopen("https://zenkelab.org/datasets/" + name, timeout=840) as response:
            raw = response.read(140_000_000)
        if hashlib.sha256(raw).hexdigest() != FILES[split]:
            raise ValueError("unrecognized SHD download")
        path.write_bytes(raw)
    if hashlib.sha256(path.read_bytes()).hexdigest() != FILES[split]:
        raise ValueError("SHD artifact does not match")
    return path


def bin_events(times, units):
    if times.ndim != 1 or times.shape != units.shape or not times.size:
        raise ValueError("no valid events")
    if (
        not np.isfinite(times).all()
        or units.dtype.kind not in "ui"
        or units.min() < 0
        or units.max() >= 700
    ):
        raise ValueError("bad event")
    frame = (times.astype(float) * 8 / 1.4).clip(0, 7).astype(np.int64)
    return np.bincount(frame * 70 + units.astype(np.int64) // 10, minlength=560).reshape(8, 70)


def convert(path):
    import h5py
    import io

    with zipfile.ZipFile(path) as archive:
        with archive.open(path.stem) as stream:
            raw = stream.read(900_000_000)
    events = outside = 0
    smallest = 1.0e8
    largest = -1.0
    with h5py.File(io.BytesIO(raw), "r") as f:
        y = np.asarray(f["labels"], dtype=np.int64)
        s = np.asarray(f["extra/speaker"], dtype=np.int64)
        times = f["spikes/times"]
        units = f["spikes/units"]
        if not len(times) == len(y) == len(units) == len(s) or s.shape != y.shape or y.ndim != 1:
            raise ValueError("bad sample metadata")
        counts = []
        for t, u in zip(times, units, strict=True):
            a = bin_events(t, u)
            counts.append(a)
            events += len(t)
            outside += int(((t < 0) | (t.astype(float) >= 1.4)).sum())
            smallest = min(smallest, float(t.min()))
            largest = max(largest, float(t.max()))
    x = np.stack(counts)
    if x.sum() != events or x.max() >= 65536:
        raise ArithmeticError("event accounting failed")
    x = x.astype(np.uint16)
    return (x, y, s), dict(
        samples=len(y),
        events=events,
        outside=outside,
        min_time=smallest,
        max_time=largest,
        max_count=int(x.max()),
        classes=np.bincount(y).tolist(),
        speakers=np.bincount(s).tolist(),
        digest=[hashlib.sha256(v.tobytes()).hexdigest() for v in (x, y, s)],
    )


def generate(root):
    root.mkdir(parents=True, exist_ok=True)
    data = []
    info = dict(sources=FILES, numpy=str(np.__version__))
    for split in FILES:
        path = download(root, split)
        t = time.perf_counter()
        values, rec = convert(path)
        rec["wall"] = time.perf_counter() - t
        info[split] = rec
        data.extend(values)
    np.savez(root / "bins.npz", *data)
    (root / "shd_counts.json").write_text(
        json.dumps(info, separators=(",", ":"), allow_nan=False) + "\n"
    )
    return info


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    print(generate(p.parse_args().root))
