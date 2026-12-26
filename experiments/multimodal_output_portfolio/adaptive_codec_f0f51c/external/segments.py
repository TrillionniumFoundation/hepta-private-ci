"""Private timing screen for the full frozen roster. No performance-based filtering."""

import argparse
import hashlib
import io
import itertools
import json
import os
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import av
import numpy as np
from scipy.signal import resample_poly

from source import SCRIPTS, manifest, verify

GROUP = {
    "train": range(1001, 1049),
    "validation": range(1049, 1064),
    "final": range(1064, 1092),
}
SLOTS = 25


class Unusable(Exception):
    """A technical exclusion listed in the protocol."""


def audio_bins(samples, rate):
    if rate <= 0:
        raise Unusable("audio_format")
    edges = (np.arange(SLOTS + 1) * rate + 9) // 10
    if len(samples) < edges[-1]:
        raise Unusable("short_audio")
    y = samples[: edges[-1]].astype(float)
    if not np.isfinite(y).all():
        raise Unusable("nonfinite_audio")
    if rate % 10 == 0:
        down = resample_poly(y.reshape(SLOTS, -1), 800, rate // 10, axis=1)
    else:
        down = np.stack(
            [
                resample_poly(y[a:b], 800, int(b - a))
                for a, b in itertools.pairwise(edges)
            ]
        )
    if down.shape != (SLOTS, 800):
        raise ArithmeticError("invalid decimation")
    return np.rint(np.clip(down * 32768, -32768, 32767)).astype("<i2")


def decode(data):
    with av.open(io.BytesIO(data)) as m:
        if not m.streams.audio or not m.streams.video:
            raise Unusable("missing_stream")
        m.streams.video[0].thread_count = 1
        images = [None] * SLOTS
        times = np.full(SLOTS, -1.0)
        rate = m.streams.audio[0].codec_context.sample_rate
        end = 0
        pieces = []
        gap = 0.0
        previous_end = 0.0
        for frame in m.decode(video=0, audio=0):
            if frame.pts is None:
                raise Unusable("time_unknown")
            t = frame.pts * frame.time_base
            if isinstance(frame, av.VideoFrame):
                slot = int((10 * t) // 1)
                if 0 <= slot < SLOTS and float(t) > times[slot]:
                    images[slot] = frame
                    times[slot] = float(t)
                continue
            if end * 10 >= SLOTS * rate:
                continue
            if frame.sample_rate != rate or frame.format.name != "fltp" or rate <= 0:
                raise Unusable("audio_format")
            gap = max(gap, abs(float(t) - end / rate), abs(float(t) - previous_end))
            if gap > 0.005 + 1e-12:
                raise Unusable("audio_discontinuity")
            pieces.append(frame.to_ndarray().mean(0))
            previous_end = float(t) + frame.samples / rate
            end += frame.samples
    if np.any(times < 0):
        if end * 10 < SLOTS * rate:
            raise Unusable("missing_video_and_short_audio")
        raise Unusable("missing_video_slot")
    if not pieces:
        raise Unusable("short_audio")
    wav = audio_bins(np.concatenate(pieces), rate)
    frames = np.stack(
        [
            f.reformat(
                width=32, height=32, format="rgb24", interpolation="AREA"
            ).to_ndarray()
            for f in images
        ]
    )
    return frames, wav, times, rate, gap


def extract(job):
    actor, bank, root, directory = job
    path = directory / f"{actor}.npz"
    ids = [v[0] for v in bank.values()]
    if path.exists():
        with np.load(path, allow_pickle=False) as f:
            if f["id"].tolist() != ids or str(f["code"]) != code():
                raise ValueError("stale cache")
        return True
    if not all((root / k).exists() for k in bank):
        return False
    rows = []
    reason = []
    for name, record in bank.items():
        raw = (root / name).read_bytes()
        verify(raw, record)
        try:
            output = decode(raw)
        except Unusable as e:
            reason.append(str(e))
        except av.error.FFmpegError:
            reason.append("decode_failure")
        else:
            rows.append(
                (*output, list(SCRIPTS).index(name.split("_")[1]), actor, record[0])
            )
            reason.append("included")
    keys = ("frames", "wav", "times", "rate", "gap", "script", "actor", "sha")
    payload = (
        dict(zip(keys, map(np.stack, zip(*rows, strict=True)), strict=True))
        if rows
        else {}
    )
    with path.open("xb") as f:
        np.savez(f, **payload, reason=np.array(reason), id=np.array(ids), code=code())
    return True


def code():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def load(directory, split):
    parts = []
    stats = Counter()
    all_ids = []
    speakers = []
    for actor in GROUP[split]:
        with np.load(directory / f"{actor}.npz", allow_pickle=False) as f:
            if str(f["code"]) != code():
                raise ValueError("decoder changed")
            reasons = f["reason"]
            all_ids.extend(f["id"].tolist())
            stats.update(reasons.tolist())
            if "included" not in reasons:
                continue
            if (
                not np.array_equal(f["sha"], f["id"][reasons == "included"])
                or not (f["actor"] == actor).all()
            ):
                raise ValueError("invalid source pairing")
            parts.append(
                {
                    k: f[k]
                    for k in (
                        "frames",
                        "wav",
                        "times",
                        "rate",
                        "gap",
                        "script",
                        "actor",
                        "sha",
                    )
                }
            )
            speakers.append(actor)
    if len(all_ids) != len(set(all_ids)) or not parts:
        raise ValueError("invalid or empty split")
    data = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    n = stats["included"]
    if data["frames"].shape != (n, SLOTS, 32, 32, 3) or data["wav"].shape != (
        n,
        SLOTS,
        800,
    ):
        raise ValueError("size mismatch")
    if not (
        (data["times"] >= np.arange(SLOTS) / 10)
        & (data["times"] < (np.arange(SLOTS) + 1) / 10)
    ).all():
        raise ValueError("timestamp boundary")
    fingerprint = hashlib.sha256()
    for key in sorted(data):
        fingerprint.update(data[key].tobytes())
    return data, {
        "eligible_actors": len(speakers),
        "roster_actors": len(GROUP[split]),
        "source": len(all_ids),
        "screen": dict(stats),
        "rates": dict(Counter(map(int, data["rate"]))),
        "max_audio_gap_s": float(data["gap"].max()),
        "scripts": np.bincount(data["script"], minlength=2).tolist(),
        "panel_sha256": fingerprint.hexdigest(),
    }


def prepare(repo, root, directory, workers):
    bank = manifest(repo)
    if len({v[0] for v in bank.values()}) != len(bank):
        raise ValueError("nonunique source")
    directory.mkdir(mode=0o700, exist_ok=True)
    jobs = [
        (
            actor,
            {k: bank[k] for k in sorted(bank) if k.startswith(str(actor) + "_")},
            root,
            directory,
        )
        for split in GROUP.values()
        for actor in split
    ]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        done = sum(pool.map(extract, jobs))
    print("completed", done, "of", len(jobs))
    for stage, actors in GROUP.items():
        if all((directory / f"{actor}.npz").exists() for actor in actors):
            print(stage, json.dumps(load(directory, stage)[1]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("repo", "root", "directory"):
        p.add_argument(name, type=Path)
    p.add_argument("--workers", type=int, default=3)
    a = p.parse_args()
    os.umask(0o077)
    prepare(**vars(a))
