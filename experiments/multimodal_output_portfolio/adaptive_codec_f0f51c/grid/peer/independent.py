"""Second implementation of the GRID media receiver. Persist only private batches."""

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

import catalogue as c


def decode(clip):
    base = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-threads",
        "1",
        "-i",
        "pipe:0",
        "-threads",
        "1",
        "-filter_threads",
        "1",
    ]
    pic = subprocess.check_output(
        [
            *base,
            "-map",
            "0:v",
            "-an",
            "-vf",
            "scale=32:32:flags=area",
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "pipe:1",
        ],
        input=clip,
        timeout=25,
    )
    rgb = np.frombuffer(pic, dtype="u1").reshape(-1, 32, 32, 3)
    pcm = subprocess.check_output(
        [*base, "-map", "0:a", "-vn", "-f", "s16le", "pipe:1"], input=clip, timeout=25
    )
    sound = np.frombuffer(pcm, dtype="<i2").reshape(-1, 2)
    if len(rgb) != 75 or not 14 * 8820 <= len(sound) <= 4 * 44100:
        raise ArithmeticError("duration")
    raw = sound[: 14 * 8820].mean(1).reshape(14, 8820)
    down = (
        np.rint(resample_poly(raw, 80, 441, axis=1)).clip(-32768, 32767).astype("<i2")
    )
    return rgb[:70].reshape(14, 5, 32, 32, 3), down


def check(home, work, n, indices):
    files = c.selected(home, n)
    target = work / f"speaker{n:02d}"
    target.mkdir(parents=True, mode=0o700, exist_ok=True)
    out = []
    for i in indices:
        members = files[i]
        f = target / f"batch{i:02d}.npz"
        if not f.exists():
            clips = c.download(home, n, members)
            image, pcm = zip(*(decode(b) for b in clips), strict=True)
            temp = f.with_suffix(".stage")
            with temp.open("xb") as stream:
                np.savez(
                    stream,
                    frames=np.stack(image),
                    wav=np.stack(pcm),
                    sha=[hashlib.sha256(b).hexdigest() for b in clips],
                    names=[Path(t.filename).stem.lower() for t in members],
                    crc=np.asarray([t.CRC for t in members], dtype="<u4"),
                )
            temp.replace(f)
        with np.load(f, allow_pickle=False) as d:
            if d["crc"].tolist() != [x.CRC for x in members] or len(set(d["sha"])) != 8:
                raise ValueError("source")
            if d["frames"].shape != (8, 14, 5, 32, 32, 3) or d["wav"].shape != (
                8,
                14,
                1600,
            ):
                raise ValueError("shape")
            out.append(
                [
                    i,
                    {
                        k: hashlib.sha256(d[k].tobytes()).hexdigest()
                        for k in ("sha", "names", "crc", "frames", "wav")
                    },
                ]
            )
        print(n, i, flush=True)
    return hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("home", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("stage", choices=("parity", "dev", "final"))
    a = p.parse_args()
    os.umask(0o077)
    if a.stage == "parity":
        print("parity", check(a.home, a.work, 3, [0, 3, 9, 15]), flush=True)
    else:
        for actor in c.GROUPS[a.stage]:
            print(
                "verified", actor, check(a.home, a.work, actor, range(16)), flush=True
            )
