"""No trainer imports. Only visible inputs and verified arrays reach inference."""

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.special import expit

import motion

PROMPTS = ("Which command did the speaker give?", "Which color did the speaker say?")
GRID = np.array(
    [
        *range(14),
        15,
        17,
        19,
        21,
        23,
        25,
        27,
        30,
        33,
        36,
        40,
        44,
        48,
        52,
        56,
        61,
        67,
        74,
        81,
    ]
)
NORMALIZERS = ("mean", "spread", "vision", "contrast")


def load(path, digest):
    if hashlib.sha256(Path(path).read_bytes()).hexdigest() != digest:
        raise ValueError("wrong receiver package")
    with np.load(path, allow_pickle=False) as z:
        data = {name: z[name] for name in z.files}
    for t in data.values():
        if t.dtype != np.float64 or not np.isfinite(t).all():
            raise ValueError("non-numeric")
    return data


@dataclass(frozen=True)
class Visible:
    prompts: tuple
    audio: np.ndarray
    video: np.ndarray
    more_audio: np.ndarray | None = None
    more_video: np.ndarray | None = None

    def __post_init__(self):
        n = len(self.prompts)
        if not n or not all(type(q) is str and q in PROMPTS for q in self.prompts):
            raise ValueError("question")
        for a, dt, shape, required in (
            (self.audio, np.int16, (n, 4, 1600), True),
            (self.video, np.uint8, (n, 4, 5, 32, 32, 3), True),
            (self.more_audio, np.int16, (n, 3, 1600), False),
            (self.more_video, np.uint8, (n, 3, 5, 32, 32, 3), False),
        ):
            if a is None and not required:
                continue
            if not isinstance(a, np.ndarray) or a.dtype != dt or a.shape != shape:
                raise ValueError("visible capture")

    @property
    def seen(self):
        return int(self.more_audio is not None) + 2 * int(self.more_video is not None)

    @property
    def cue(self):
        return np.array([PROMPTS.index(q) for q in self.prompts], dtype=np.int64)

    @property
    def history(self):
        wav = self.audio[:, 1:] if self.more_audio is None else self.more_audio
        film = self.video if self.more_video is None else self.more_video
        return wav.reshape(-1, 6, 800), film[:, -1, -1]

    def observe(self, which):
        if which == 1 and self.more_audio is not None:
            energy = lambda v: np.log1p(np.mean(v.astype(float) ** 2, axis=(1, 2)))
            return energy(self.more_audio) - energy(self.audio[:, 1:])
        if which == 2 and self.more_video is not None:
            f = self.more_video[:, -1, -1].astype(float) - self.video[:, -1, -1]
            return np.mean(f * f, axis=(1, 2, 3))
        raise ValueError("signal not admitted")


def acoustic(a):
    signal = a.reshape(len(a), -1, 160) * (np.hanning(160) / 32768)
    power = np.abs(np.fft.rfft(signal)) ** 2
    means = np.add.reduceat(power, GRID[:-1], axis=-1) / np.diff(GRID)
    return np.log1p(np.sqrt(means) * 40)


def visual(v):
    return (
        v.reshape(len(v), -1, 8, 4, 8, 4, 3)
        .mean(axis=(3, 5, 6))
        .reshape(len(v), -1, 64)
        / 255
    )


def channels(d, v):
    for k, size in zip(NORMALIZERS, (64, 64, 128, 128), strict=True):
        if d[k].shape != (size,) or not np.isfinite(d[k]).all():
            raise ValueError("normalization")
    if np.min(d["spread"]) < 0.08 or np.min(d["contrast"]) < 0.02:
        raise ValueError("scale")
    out = []
    for fn, total, src, paid, u, s in (
        (acoustic, 70, v.audio, v.more_audio, d["mean"], d["spread"]),
        (visual, 35, v.video, v.more_video, d["vision"], d["contrast"]),
    ):
        live = fn(src)
        center = live.mean(axis=1, keepdims=True)
        if paid is not None:
            live = np.concatenate([live, fn(paid)], 1)
        x = np.zeros((len(src), total, len(u)))
        x[:, : live.shape[1]] = np.clip(
            (np.dstack((live, live - center)) - u) / s, -6, 6
        )
        out.append(x)
    return out


def affine(x, model, layer):
    return x @ model[layer + ".weight"].T + model[layer + ".bias"]


def apply(x, model, layer):
    h = affine(x, model, layer + ".0")
    r = h - h.mean(axis=-1, keepdims=True)
    z = r / np.sqrt(np.mean(r**2, axis=-1, keepdims=True) + 1.0e-5)
    a = model[layer + ".1.weight"] * z + model[layer + ".1.bias"]
    return a * expit(a)


def encode(x, model, name):
    h = apply(x, model, name + ".first")
    padded = np.pad(h, ((0, 0), (2, 2), (0, 0)))
    win = np.lib.stride_tricks.sliding_window_view(padded, 5, axis=1)
    y = apply(
        win[:, :: x.shape[1] // 35].reshape(len(h), 35, 160), model, name + ".lag"
    )
    z = y.reshape(len(h), 7, 5, 48).max(axis=2)
    return apply(z.reshape(len(h), 336), model, name + ".pool")


def begin(x, y, q, seen, model):
    data = np.hstack(
        (
            encode(x, model, "voice"),
            encode(y, model, "vision"),
            np.eye(2)[q],
            np.eye(4)[seen],
        )
    )
    h = affine(apply(data, model, "merge"), model, "merge.3")
    return motion.LOW + motion.SPAN * expit(h)


@dataclass(frozen=True)
class Heads:
    logits: np.ndarray
    sound: np.ndarray
    residual: np.ndarray


def emit(boundaries, cue, model):
    n = len(cue)
    clock = np.broadcast_to(np.eye(3), (n, 3, 3))
    if not np.array_equal(model["timing"], clock[0]):
        raise ValueError("timing")
    z = 2 * (boundaries - motion.LOW) / motion.SPAN - 1
    y = np.concatenate([z, clock], 2)
    for k in ("time.0", "time.2"):
        y = affine(y, model, k)
        y *= expit(y)
    final = y[:, -1]
    logits = affine(final, model, "text").reshape(n, 2, 4)[np.arange(n), cue]
    sound = np.logaddexp(0.0, affine(y, model, "sound")).reshape(n, 6, 16)
    image = affine(final, model, "still")[:, None]
    video = affine(y, model, "film").reshape(n, 15, 64)
    residual = 0.18 * np.tanh(np.concatenate((video, image), 1)).reshape(n, 16, 8, 8)
    return Heads(logits, sound, residual)


def forward(model, kind, norm, available):
    x, y = channels(norm, available)
    q = available.cue
    initial = begin(x, y, q, np.full(len(q), available.seen), model)
    trajectory = motion.triplet(initial, model, kind)
    return emit(trajectory, q, model)
