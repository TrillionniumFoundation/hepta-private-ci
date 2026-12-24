"""Public data. PenDigits exposure is development only. Speech starts from WAV."""

import hashlib
import json
import os
import sys
import zipfile
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fixed_upper_pilot_20261222.prepare import decode, protocol


def speech():
    from scipy.fft import dct
    from scipy.io import wavfile

    root = Path(os.environ["FSDD"]) / "recordings"
    fft_hz = np.fft.rfftfreq(256, 1 / 8000)
    edges = 700 * np.expm1(np.linspace(0, np.log1p(4000 / 700), 28))
    lo, mid, hi = (a[:, None] for a in (edges[:-2], edges[1:-1], edges[2:]))
    bank = np.maximum(0.0, np.minimum((fft_hz - lo) / (mid - lo), (hi - fft_hz) / (hi - mid)))
    out, digest = [], hashlib.sha256()
    for path in sorted(root.glob("*.wav")):
        label, speaker, number = path.stem.split("_")
        digest.update(path.name.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
        rate, y = wavfile.read(path)
        if rate != 8000 or y.ndim != 1:
            raise ValueError("FSDD expects 8kHz mono audio")
        y = y.astype(float)
        y /= max(1.0, np.max(np.abs(y)))
        y = np.pad(y, (100, 100))
        win = np.lib.stride_tricks.sliding_window_view(y, 200)[::80] * np.hanning(200)
        power = abs(np.fft.rfft(win, n=256, axis=-1)) ** 2
        mel = dct(np.log(1e-6 + power @ bank.T), norm="ortho", axis=1)[:, :16]
        # Eight equal spans, including the last sample. No train/test joint fitting.
        features = np.stack([v.mean(0) for v in np.array_split(mel, 8)])
        out.append((features, int(label), speaker, int(number)))
    if len({(y, s, i) for _, y, s, i in out}) != 3000:
        raise ValueError("incomplete FSDD snapshot")
    x, y, speaker, i = map(np.array, zip(*out))
    if not np.isfinite(x).all():
        raise ArithmeticError("invalid features")
    return x, y, speaker, i, digest.hexdigest()


def load(task):
    if task == "pen":
        spec = protocol()["data"]
        path = HERE.parents[2] / spec["archive"]
        key = hashlib.sha256(path.read_bytes()).hexdigest()
        if key != spec["archive_sha256"]:
            raise ValueError("PenDigits archive changed")
        with zipfile.ZipFile(path) as archive:
            train = decode(archive.read(spec["fit_member"]), 5999)
            evaluation = decode(archive.read(spec["development_member"]), 1495)
    elif task == "digits":
        from sklearn.datasets import load_digits
        from sklearn.model_selection import train_test_split

        x, y = load_digits(return_X_y=True)
        key = hashlib.sha256(x.tobytes() + y.tobytes()).hexdigest()
        tr, ev = train_test_split(np.arange(len(y)), stratify=y, test_size=0.25, random_state=1224)
        x = x.reshape(-1, 8, 8)
        train, evaluation = (x[tr], y[tr]), (x[ev], y[ev])
    else:
        x, y, speakers, index, key = speech()
        if task == "speech":
            mask = index < 5
        elif task.startswith("speaker-") and task[8:] in speakers:
            mask = speakers == task[8:]
        else:
            raise ValueError(task)
        train, evaluation = (x[~mask], y[~mask]), (x[mask], y[mask])
    mean, std = train[0].mean((0, 1)), train[0].std((0, 1)).clip(0.0001)

    def convert(data):
        x, y = data
        return torch.tensor((x - mean) / std, dtype=torch.float32), torch.tensor(y, dtype=torch.long)

    return *convert(train), *convert(evaluation), key
