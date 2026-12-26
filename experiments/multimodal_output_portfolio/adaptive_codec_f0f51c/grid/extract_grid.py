"""Public GRID-Corpus 1.0 speech with associated video. Private local caches only."""

import argparse
import hashlib
import io
import os
import time
from pathlib import Path

import av
import numpy as np
from scipy.signal import resample_poly

import catalogue as c

TICKS = 14
SOURCE_HZ = 44100


def decode(raw):
    frames = []
    pcm = []
    with av.open(io.BytesIO(raw)) as f:
        if len(f.streams.video) != 1 or len(f.streams.audio) != 1:
            raise ValueError("missing stream")
        v = f.streams.video[0]
        v.thread_count = 1
        if v.average_rate != 25 or f.streams.audio[0].rate != SOURCE_HZ:
            raise ValueError("clock")
        end = 0
        for b in f.decode(video=0, audio=0):
            if isinstance(b, av.VideoFrame):
                if len(frames) < 5 * TICKS:
                    if abs(float(b.time) - len(frames) * 0.04) > 0.001:
                        raise ValueError("video gap")
                    frames.append(
                        b.reformat(
                            width=32, height=32, format="rgb24", interpolation="AREA"
                        ).to_ndarray()
                    )
            elif end < TICKS * 8820:
                if b.format.name != "s16p" or abs(round(b.time * SOURCE_HZ) - end) > 1:
                    raise ValueError("sound gap")
                pcm.append(b.to_ndarray().mean(0))
                end += b.samples
            if end >= TICKS * 8820 and len(frames) >= 5 * TICKS:
                break
    if end < TICKS * 8820 or len(frames) != 5 * TICKS:
        raise ValueError("too short")
    chunks = np.concatenate(pcm)[: TICKS * 8820].reshape(TICKS, 8820)
    # No resampling across observation decisions at multiples of 200 ms.
    low = resample_poly(chunks, 80, 441, axis=1)
    wav = np.rint(low.clip(-32768, 32767)).astype("<i2")
    if wav.shape != (TICKS, 1600):
        raise ArithmeticError("resample")
    return np.stack(frames).reshape(TICKS, 5, 32, 32, 3), wav


def code():
    return hashlib.sha256(
        b"".join(t.read_bytes() for t in (Path(__file__), Path(c.__file__), c.PLAN))
    ).hexdigest()


def process(home, work, n, i, group, inputs=None):
    dest = work / f"speaker{n:02d}"
    dest.mkdir(mode=0o700, exist_ok=True)
    file = dest / f"batch{i:02d}.npz"
    names = np.array([Path(t.filename).stem.lower() for t in group])
    crc = np.array([t.CRC for t in group], dtype="<u4")
    stamp = code()
    if file.exists():
        with np.load(file, allow_pickle=False) as d:
            if not (
                d["version"].item() == stamp
                and np.array_equal(d["names"], names)
                and np.array_equal(d["crc"], crc)
            ):
                raise RuntimeError("stale group")
            return int(d["good"].sum())
    data = c.download(home, n, group) if inputs is None else inputs
    failures = []
    hashes = []
    x = np.zeros((8, TICKS, 5, 32, 32, 3), dtype="u1")
    y = np.zeros((8, TICKS, 1600), dtype="<i2")
    for j, (entry, b) in enumerate(zip(group, data, strict=True)):
        if c.zlib.crc32(b) != entry.CRC:
            raise ValueError("member")
        hashes.append(hashlib.sha256(b).hexdigest())
        try:
            x[j], y[j] = decode(b)
            failures.append("")
        except (ValueError, av.error.FFmpegError) as error:
            failures.append(str(error)[:80])
    good = np.array([not e for e in failures])
    payload = {
        "wav": y,
        "frames": x,
        "good": good,
        "crc": crc,
        "reason": failures,
        "version": stamp,
        "sha": hashes,
        "names": names,
    }
    if code() != stamp:
        raise RuntimeError("source changed")
    tmp = file.with_suffix(".writing")
    with tmp.open("xb") as stream:
        np.savez(stream, **payload)
    with np.load(tmp, allow_pickle=False) as d:
        if any(not np.array_equal(d[k], v) for k, v in payload.items()):
            raise RuntimeError("cache write")
    tmp.replace(file)
    print(n, i, int(sum(good)), sorted(set(failures)), flush=True)
    return int(sum(good))


def run(home, work, start, step):
    t0 = time.monotonic()
    for n in c.ACTORS[start::step]:
        try:
            groups = c.selected(home, n)
        except (OSError, ValueError) as exc:
            print("index error", n, repr(exc), flush=True)
            continue
        count = 0
        for i, g in enumerate(groups):
            try:
                count += process(home, work, n, i, g)
            except (OSError, ValueError) as exc:
                print("read error", n, i, repr(exc), flush=True)
        print("finished", n, count, round(time.monotonic() - t0, 2), flush=True)


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("home", type=Path)
    args.add_argument("work", type=Path)
    args.add_argument("start", type=int)
    args.add_argument("step", type=int)
    os.umask(0o077)
    run(**vars(args.parse_args()))
