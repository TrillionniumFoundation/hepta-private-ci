"""Four short forecasts, paired language instructions and disjoint online grants."""

from dataclasses import dataclass

import numpy as np
import torch
from blend_rule import sample_weights
from media import bands, small
from nine_data import T

SIZE = 260
CUES = ("Compare with the first 0.4 seconds.", "Compare with the latest 0.4 seconds.")
WORDS = tuple(
    f"Sound energy {sound} and motion {motion}.".encode()
    for sound in ("did not rise", "rose")
    for motion in ("did not rise", "rose")
)


def energy(wav):
    if wav.dtype != np.int16 or wav.shape[1:] != (4, 800):
        raise ValueError("PCM grid")
    return (wav.astype(np.int64) ** 2).sum((1, 2))


def motion(frames):
    if frames.dtype != np.uint8 or frames.shape[1:] != (4, 32, 32, 3):
        raise ValueError("RGB grid")
    return (np.diff(frames.astype(np.int64), axis=1) ** 2).sum((1, 2, 3, 4))


def labels(raw):
    w, f = raw["wav"], raw["frames"]
    y = energy(w[:, 16:20])
    z = motion(f[:, 16:20])
    return np.concatenate(
        [
            2 * (y > energy(w[:, i : i + 4])) + (z > motion(f[:, i : i + 4]))
            for i in (0, 8)
        ]
    )


def prefix(w, f):
    if w.shape != (len(f), 12, 800) or f.shape != (len(w), 12, 32, 32, 3):
        raise ValueError("incomplete prefix")
    history = bands(w[:, [0, 1, 2, 3, 8, 9, 10, 11]])[1].reshape(len(w), 128)
    vision = small(f)
    delta = vision[:, -2:].mean(1) - vision[:, -5:-3].mean(1)
    levels = np.column_stack(
        [v for i in (0, 8) for v in (energy(w[:, i : i + 4]), motion(f[:, i : i + 4]))]
    )
    return np.hstack((history, vision[:, -1], delta, np.log1p(levels)))


def supplied(channel, new):
    if channel == 1 and new.shape[1:] == (4, 800) and new.dtype == np.int16:
        value = bands(new)[1].reshape(len(new), 64)
    elif channel == 2 and new.shape[1:] == (4, 32, 32, 3) and new.dtype == np.uint8:
        value = small(new).reshape(len(new), 256)
    else:
        raise ValueError("invalid grant")
    return np.pad(value, ((0, 0), (0, SIZE - value.shape[1])))


def design(raw):
    f, w = raw["frames"], raw["wav"]
    return np.stack(
        (
            prefix(w[:, :12], f[:, :12]),
            supplied(1, w[:, 12:16]),
            supplied(2, f[:, 12:16]),
        ),
        1,
    )


@dataclass(frozen=True)
class Constants:
    mean: np.ndarray
    sd: np.ndarray
    template: np.ndarray

    def transform(self, channel, value, question=None):
        if (
            channel not in (0, 1, 2)
            or value.shape != (len(value), SIZE)
            or (question is None) != (channel != 0)
        ):
            raise ValueError("wrong content")
        z = np.clip((value - self.mean[channel]) / self.sd[channel], -5, 5)
        cue = np.zeros((len(value), 2))
        if question is not None:
            if (
                question.shape != (len(value),)
                or question.dtype.kind not in "iu"
                or not np.isin(question, [0, 1]).all()
            ):
                raise ValueError("request")
            cue[np.arange(len(value)), question] = 1
        return np.hstack((z, cue))


def fit(train):
    x = design(train)
    return Constants(
        x.mean(0), np.maximum(x.std(0), 1e-5), train["frames"][:, 11].mean(0)
    )


def inputs(raw, const):
    x = design(raw)
    cue = np.repeat(np.arange(2), len(x))
    return np.stack(
        [
            const.transform(k, np.tile(x[:, k], (2, 1)), None if k else cue)
            for k in range(3)
        ],
        1,
    )


def moments(f, w, const, representation):
    if representation not in ("A", "B"):
        raise ValueError("content state")
    y = f[:, [20, 16, 17, 18, 19]].astype(float) / 255
    tile, mse = [], []
    for slot in (11, 15):
        ref = f[:, slot] if representation == "A" else const.template[None]
        err = ref[:, None] / 255 - y
        tile.append(err.reshape(len(w), 5, 8, 4, 8, 4, 3).mean((3, 5, 6)))
        mse.append((err**2).mean((2, 3, 4)))
    return {
        "tile": np.stack(tile, 1),
        "mse": np.stack(mse, 1),
        "target": bands(w[:, 16:20])[1],
    }


def batch(raw, const, representation):
    n = len(raw["actor"])
    blocks = [
        moments(
            raw["frames"][i : i + 64], raw["wav"][i : i + 64], const, representation
        )
        for i in range(0, n, 64)
    ]
    arrays = {k: np.concatenate([v[k] for v in blocks] * 2) for k in blocks[0]}
    arrays.update(
        x=inputs(raw, const),
        label=labels(raw),
        allowed=np.ones((2 * n, 4), dtype=bool),
        prob=sample_weights(np.tile(raw["actor"], 2)),
    )
    if not all(np.isfinite(x).all() and len(x) == 2 * n for x in arrays.values()):
        raise ValueError("invalid training inputs")
    dtypes = {"label": torch.long, "allowed": torch.bool}
    return {k: torch.tensor(x, dtype=dtypes.get(k, T)) for k, x in arrays.items()}
