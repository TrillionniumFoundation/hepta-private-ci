"""Paired speech, still, motion and script features. No raw media in the result tree."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

import numpy as np
from scipy.fft import dct, dctn

from clips import COMMIT, LABELS, additional, assignments, pointers, verify

N = 8
GROUPS = ["train", "valid", "test", "transfer"]
# Official README notes two defective FLV files in the additional transfer panel.
DEFECTS = {"1076_MTI_NEU_XX.flv", "1076_MTI_SAD_XX.flv"}


def text_features(scripts):
    readme = subprocess.check_output(
        ["git", "-C", os.environ["CREMA"], "show", "HEAD:README.md"]
    ).decode()
    lookup = {}
    for text, code in re.findall(r"^- (.+?) \(([A-Z]{3})\)\.?$", readme, re.M):
        if code not in scripts:
            continue
        chars = [
            ord(c) - 97 if c != " " else 26 for c in text.lower() if "a" <= c <= "z" or c == " "
        ]
        lookup[code] = np.stack([v.mean(0) for v in np.array_split(np.eye(27)[chars], N)])
    if set(lookup) != scripts:
        raise ValueError("script mapping")
    return lookup


def speech(y):
    # A 25 ms window every 10 ms, including a short zero-padded edge.
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(y, (200, 200)), 400)[::160].astype(
        float
    )
    frames = frames - frames.mean(1, keepdims=True)
    energy = np.log(np.sqrt(np.mean(frames**2, 1)) + 1e-6)
    zcr = np.mean(np.diff(frames > 0, axis=1), axis=1)
    spec = abs(np.fft.rfft(frames * np.hanning(400), n=512)) ** 2
    hz = np.fft.rfftfreq(512, 1 / 16000)
    edges = 700 * np.expm1(np.linspace(0, np.log1p(8000 / 700), 30))
    lo, mid, hi = [v[:, None] for v in (edges[:-2], edges[1:-1], edges[2:])]
    bank = np.maximum(0, np.minimum((hz - lo) / (mid - lo), (hi - hz) / (hi - mid)))
    cep = dct(np.log(spec @ bank.T + 1e-7), norm="ortho", axis=1)[:, :13]
    centroid = (spec @ hz) / (spec.sum(1) + 1e-7)
    ac = np.fft.irfft(abs(np.fft.rfft(frames, n=1024)) ** 2, n=1024)
    pitch = ac[:, 40:240].argmax(1) + 40
    voiced = ac[np.arange(len(ac)), pitch] / (ac[:, 0] + 1e-8)
    a = np.column_stack((cep, energy, zcr, centroid, voiced, voiced * np.log(16000 / pitch)))
    return np.stack([np.concatenate([g.mean(0), g.std(0)]) for g in np.array_split(a, N)])


def visual(raw):
    # Separate static appearance and within-clip variation, sharing one recording.
    image = raw[len(raw) // 2].astype(float) / 255
    pooled = image.reshape(8, 4, 8, 4).mean((1, 3))
    edges = np.gradient(image)
    contrast = np.hypot(*edges).reshape(8, 4, 8, 4).mean((1, 3))
    still = np.tile(
        np.concatenate(
            (
                dctn(pooled, norm="ortho")[:5, :5].flatten(),
                contrast.reshape(4, 2, 4, 2).mean((1, 3)).flatten(),
            )
        ),
        (N, 1),
    )
    frames = raw.astype(float) / 255
    centered = frames - frames.mean(0)
    d = dctn(centered, axes=(-2, -1), norm="ortho")[:, :4, :4].reshape(len(frames), 16)
    e = (
        np.abs(np.diff(frames, axis=0, prepend=frames[:1]))
        .reshape(-1, 4, 8, 4, 8)
        .mean((2, 4))
        .reshape(len(frames), 16)
    )
    motion = np.stack(
        [np.concatenate((d[g].mean(0), e[g].mean(0))) for g in np.array_split(np.arange(len(d)), N)]
    )
    return still, motion


def decode(path):
    common = [
        "ffmpeg",
        "-nostdin",
        "-loglevel",
        "error",
        "-threads",
        "1",
        "-i",
        str(path),
        "-filter_threads",
        "1",
    ]
    video = subprocess.check_output(
        common
        + [
            "-map",
            "0:v:0",
            "-vf",
            "fps=20,crop=280:300:100:20,scale=32:32:flags=area",
            "-pix_fmt",
            "gray",
            "-f",
            "rawvideo",
            "-",
        ],
        timeout=20,
    )
    audio = subprocess.check_output(
        common + ["-map", "0:a:0", "-ar", "16000", "-ac", "1", "-f", "f32le", "-"], timeout=20
    )
    x = np.frombuffer(video, dtype=np.uint8).reshape(-1, 32, 32)
    y = np.frombuffer(audio, dtype="<f4")
    if not (N <= len(x) <= 400 and 1600 <= len(y) <= 320000 and y.std() > 1e-6):
        raise ArithmeticError(f"invalid stream length or sound {path.name}")
    s, m = visual(x)
    a = speech(y)
    return a, s, m, np.array([len(x), len(y)], dtype=np.int64)


def prepare(partial=False, followup=False):
    root = Path(os.environ["AV_CACHE"])
    raw = root / "files"
    targets = additional() if followup else assignments()
    text = text_features({s for _, _, s, _ in targets})
    index = pointers(os.environ["CREMA"], followup=followup)
    # Key scratch features to the exact decoder code and input content.
    tag = sha256(Path(__file__).read_bytes()).hexdigest()[:16]
    scratch = root / ("encoded-" + tag)
    scratch.mkdir(exist_ok=True)

    def compute(name):
        path = raw / name
        if partial and not path.exists():
            return None
        if not verify(path, index[name]):
            raise ValueError(name)
        if followup and name in DEFECTS:
            return None
        file = scratch / (index[name][0] + ".npz")
        if not file.exists():
            a, s, m, length = decode(path)
            np.savez(file, a=a, s=s, m=m, length=length)
        with np.load(file, allow_pickle=False) as r:
            return tuple(r[k] for k in ("a", "s", "m", "length"))

    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(compute, index))
    if partial:
        return dict(ready=sum(r is not None for r in rows), total=len(rows))
    if followup:
        if {n for n, r in zip(index, rows) if r is None} != DEFECTS:
            raise ArithmeticError("unexpected source failure")
        targets = [t for t, r in zip(targets, rows) if r is not None]
        rows = [r for r in rows if r is not None]
    a, s, m, l = map(np.stack, zip(*rows))
    group, actor, script, y = zip(*targets)
    data = dict(
        audio=a.astype("f4"),
        still=s.astype("f4"),
        motion=m.astype("f4"),
        text=np.stack([text[k] for k in script]).astype("f4"),
    )
    data.update(
        target=np.array([LABELS.index(k) for k in y]),
        group=np.array([GROUPS.index(k) for k in group]),
        actor=np.array(actor),
        length=l,
    )
    for k, v in data.items():
        if not np.isfinite(v).all():
            raise ArithmeticError(k)
    digest = sha256()
    for name, pair in index.items():
        digest.update(name.encode() + b"\0" + bytes.fromhex(pair[0]))
    result = dict(
        commit=COMMIT,
        manifest=digest.hexdigest(),
        decoder=tag,
        ffmpeg=subprocess.check_output(["ffmpeg", "-version"]).decode().splitlines()[0],
        inputs=len(rows),
        actors=len(set(actor)),
        bytes=sum(pair[1] for pair in index.values()),
        audio_seconds=float(l[:, 1].sum() / 16000),
        frames=int(l[:, 0].sum()),
        max_duration_difference=float(abs(l[:, 1] / 16000 - l[:, 0] / 20).max()),
        shape={k: list(v.shape) for k, v in data.items()},
        digests={k: sha256(v.tobytes()).hexdigest() for k, v in data.items()},
    )
    if followup:
        result.update(verified_files=len(index), abstain=sorted(DEFECTS))
    np.savez(root / ("followup.npz" if followup else "panel.npz"), **data)
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--partial", action="store_true")
    ap.add_argument("--followup", action="store_true")
    args = ap.parse_args()
    print(json.dumps(prepare(args.partial, args.followup), indent=2, allow_nan=False))
