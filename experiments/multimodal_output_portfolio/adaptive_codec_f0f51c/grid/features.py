"""Keep admitted evidence, held targets and transport references separate."""

from dataclasses import dataclass

import numpy as np
import torch
from media import bands, small

QUESTIONS = ("Which command did the speaker give?", "Which color did the speaker say?")
TOKENS = (("bin", "lay", "place", "set"), ("blue", "green", "red", "white"))
FIELDS = ("command", "color")
SEGMENTS = 7
EASY = 4
AUDIO = 1
VIDEO = 2
GRID = np.array(
    [
        0,
        1,
        2,
        3,
        4,
        5,
        6,
        7,
        8,
        9,
        10,
        11,
        12,
        13,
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
WINDOW = np.hanning(160)


def request(text):
    if not isinstance(text, str) or text not in QUESTIONS:
        raise ValueError("unknown GRID task")
    return QUESTIONS.index(text)


def answer(cue, pred):
    if (
        type(cue) is not int
        or type(pred) is not int
        or cue not in (0, 1)
        or pred not in range(4)
    ):
        raise ValueError("word")
    return f"The {FIELDS[cue]} is {TOKENS[cue][pred]}.\n".encode("ascii")


def sound(w):
    if (
        w.dtype != np.int16
        or w.ndim != 3
        or w.shape[1] not in (4, 3)
        or w.shape[2] != 1600
    ):
        raise ValueError("audio capture")
    # Each FFT touches a single complete 20 ms block.
    spec = np.fft.rfft(w.astype(float).reshape(len(w), -1, 160) / 32768 * WINDOW)
    power = np.add.reduceat(np.abs(spec) ** 2, GRID[:-1], axis=2) / np.diff(GRID)
    return np.log1p(40 * np.sqrt(power))


def frames(v):
    if (
        v.dtype != np.uint8
        or v.ndim != 6
        or v.shape[1] not in (4, 3)
        or v.shape[2:] != (5, 32, 32, 3)
    ):
        raise ValueError("video capture")
    return small(v)


@dataclass(frozen=True)
class Evidence:
    acoustic: np.ndarray
    visual: np.ndarray
    seen: np.ndarray
    cue: np.ndarray


@dataclass(frozen=True)
class Norm:
    mean: np.ndarray
    spread: np.ndarray
    vision: np.ndarray
    contrast: np.ndarray

    def audio(self, rows):
        return ((rows - self.mean) / self.spread).clip(-6, 6)

    def picture(self, rows):
        return ((rows - self.vision) / self.contrast).clip(-6, 6)


def root(sound0, image0):
    if len(sound0) != len(image0) or sound0.shape[1] != 4 or image0.shape[1] != 4:
        raise ValueError("visible prefix")
    return sound(sound0), frames(image0)


def normalize(v, a_centers, v_centers):
    audio, video = v
    return np.concatenate((audio, (audio - a_centers)), 2), np.concatenate(
        (video, video - v_centers), 2
    )


def fit(raw):
    a, f = root(raw["audio"][:, :EASY], raw["video"][:, :EASY])
    x, y = normalize((a, f), a.mean(1, keepdims=True), f.mean(1, keepdims=True))
    return Norm(
        x.mean((0, 1)),
        x.std((0, 1)).clip(0.08),
        y.mean((0, 1)),
        y.std((0, 1)).clip(0.02),
    )


def visible(norm, questions, w0, v0, w1=None, v1=None):
    """Production boundary. No input for an unpurchased channel."""
    a, f = root(w0, v0)
    cue = np.asarray([request(q) for q in questions], dtype=np.int64)
    if len(cue) != len(a):
        raise ValueError("request count")
    a0, f0 = normalize((a, f), a.mean(1, keepdims=True), f.mean(1, keepdims=True))
    x = np.zeros((len(a), 70, 64))
    y = np.zeros((len(a), 35, 128))
    x[:, :40] = norm.audio(a0)
    y[:, :20] = norm.picture(f0)
    if w1 is not None:
        b = sound(w1)
        if b.shape != (len(a), 30, 32):
            raise ValueError("sound extension")
        x[:, 40:] = norm.audio(np.concatenate((b, b - a.mean(1, keepdims=True)), 2))
    if v1 is not None:
        c = frames(v1)
        if c.shape != (len(a), 15, 64):
            raise ValueError("video extension")
        y[:, 20:] = norm.picture(np.concatenate((c, c - f.mean(1, keepdims=True)), 2))
    seen = np.full(
        len(a), int(w1 is not None) + 2 * int(v1 is not None), dtype=np.int64
    )
    return Evidence(x, y, seen, cue)


def changes(raw):
    """An A change uses only A evidence. A V change uses only V evidence."""
    a = raw["audio"][:, :7].astype(float)
    f = raw["video"][:, [3, 6], 4].astype(float)
    delta = np.log1p(np.mean(a[:, 4:7] ** 2, (1, 2))) - np.log1p(
        np.mean(a[:, 1:4] ** 2, (1, 2))
    )
    return np.stack([delta, np.mean((f[:, 0] - f[:, 1]) ** 2, (1, 2, 3))], 1)


def goals(raw):
    sound_goal = bands(raw["audio"][:, 7:10].reshape(-1, 6, 800))[1]
    # First 15 frames describe motion. The last one, at 2 s, is a separate image.
    video = raw["video"][:, 7:11].reshape(-1, 20, 32, 32, 3)[:, :16]
    anchors = raw["video"][:, [3, 6], 4]
    all_tile = []
    all_mse = []
    for i in (0, 1):
        err = (anchors[:, None, i].astype(float) - video) / 255
        all_tile.append(err.reshape(len(err), 16, 8, 4, 8, 4, 3).mean((3, 5, 6)))
        all_mse.append((err**2).mean((2, 3, 4)))
    return {
        "sound": sound_goal,
        "tile": np.stack(all_tile, 1),
        "mse": np.stack(all_mse, 1),
        "labels": raw["labels"],
    }


def dataset(norm, raw):
    """Full bank for supervised fitting. Targets are never passed to the encoder."""
    chunks = []
    for lo in range(0, len(raw["actor"]), 96):
        sl = slice(lo, lo + 96)
        a = raw["audio"][sl]
        v = raw["video"][sl]
        bank = visible(
            norm, [QUESTIONS[0]] * len(a), a[:, :4], v[:, :4], a[:, 4:7], v[:, 4:7]
        )
        part = goals(
            {k: d[sl] for k, d in raw.items() if k in ("video", "labels", "audio")}
        )
        chunks.append({**part, "x": bank.acoustic, "y": bank.visual})
    return {
        k: torch.from_numpy(np.concatenate([d[k] for d in chunks])) for k in chunks[0]
    }
