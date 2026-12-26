"""Hold out the grading target until after generation and file recovery."""

import itertools
from dataclasses import dataclass

import numpy as np

FIELDS = (
    "text",
    "image",
    "audio",
    "video",
    "pcm_error",
    "motion_error",
    "image_mse",
    "spectral_mse",
    "video_mse",
    "pcm_clipped",
)


@dataclass(frozen=True)
class Future:
    requested: np.ndarray
    pcm: np.ndarray
    rgb: np.ndarray

    def __post_init__(self):
        n = len(self.requested)
        if (
            self.requested.shape != (n,)
            or not np.isin(self.requested, range(4)).all()
            or self.pcm.shape != (n, 6, 800)
            or self.pcm.dtype != np.int16
            or self.rgb.shape != (n, 16, 32, 32, 3)
            or self.rgb.dtype != np.uint8
        ):
            raise ValueError("target")

    @classmethod
    def from_bank(cls, raw, i, cue):
        a = raw["audio"][i, 7:10].reshape(-1, 6, 800)
        v = raw["video"][i, 7:11].reshape(-1, 20, 32, 32, 3)[:, :16]
        return cls(raw["labels"][i, cue], a, v)


def spectrum(wave):
    # Individual bands in 10 Hz units. Use a separate summation from generation.
    boundaries = (
        0,
        5,
        10,
        16,
        24,
        34,
        47,
        62,
        80,
        104,
        132,
        163,
        198,
        238,
        285,
        339,
        401,
    )
    fft = np.fft.rfft(wave.astype(np.float64)) / 32768
    power = fft.real**2 + fft.imag**2
    bands = [
        np.mean(power[..., a:b], axis=-1) for a, b in itertools.pairwise(boundaries)
    ]
    return np.log1p(20 * np.sqrt(np.stack(bands, axis=-1)))


def scores(rec, truth):
    if len(truth.requested) != len(rec.word):
        raise ValueError("tasks")
    words = (rec.word == truth.requested).astype(float)
    pixel = (rec.frames.astype(float) - truth.rgb) / 255
    frame = np.mean(pixel**2, axis=(2, 3, 4))
    still = frame[:, -1]
    video = frame[:, :15].mean(1)
    motion = np.mean(np.diff(pixel[:, :15], axis=1) ** 2, axis=(1, 2, 3, 4))
    wave = np.mean(((rec.audio.astype(float) - truth.pcm) / 32768) ** 2, axis=(1, 2))
    spec = np.mean((spectrum(rec.audio) - spectrum(truth.pcm)) ** 2, axis=(1, 2))
    clipped = np.mean((rec.audio == 32767) | (rec.audio == -32768), axis=(1, 2))
    out = np.column_stack(
        (
            words,
            1 / (1 + still / 0.0025),
            1 / (1 + spec),
            1 / (1 + video / 0.0025),
            wave,
            motion,
            still,
            spec,
            video,
            clipped,
        )
    )
    if (
        out.shape != (len(words), len(FIELDS))
        or not np.isfinite(out).all()
        or (out < 0).any()
        or (out[:, :4] > 1).any()
    ):
        raise ArithmeticError("scores")
    return out


def gross(rows):
    q = rows[..., :4]
    return (q.sum(axis=-1) + 4 * q.min(axis=-1)) / 8
