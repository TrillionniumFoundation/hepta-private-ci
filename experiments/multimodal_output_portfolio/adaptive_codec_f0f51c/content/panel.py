"""Private speech continuation panels. No target features enter the encoder."""

import argparse
import os
from pathlib import Path

import numpy as np
from media import BANDS, Observation, Outputs, bands, features, load, roster

GROUPS = {
    "train": range(1, 13),
    "validation": range(13, 17),
    "diagnostic": range(17, 25),
}


def visible(data, mask):
    if type(mask) is not int or mask not in (0, 1, 2):
        raise ValueError("one grant at most")
    n = len(data["frames"])
    return Observation(
        data["wav"][:, : 20 if mask == 1 else 16],
        data["frames"][:, : 20 if mask == 2 else 16],
        data["frames"][:, 15],
        np.zeros(n, dtype=int),
        mask,
    )


def design(data):
    return np.stack([features(visible(data, i)) for i in range(3)], axis=1)


def training_terms(data):
    # A constant offset for each 4x4 RGB tile in the 32x32 output. In the
    # continuous loss it is sufficient to save moments of the unshifted error.
    n = len(data["frames"])
    target = data["frames"][:, [24, 20, 21, 22, 23]].astype(float) / 255
    _, spec = bands(data["wav"][:, 20:24])
    bias = []
    mse = []
    for i in (0, 1, 2):
        obs = visible(data, i)
        base = obs.visual[:, -1, None].astype(float) / 255
        delta = base - target
        bias.append(delta.reshape(n, 5, 8, 4, 8, 4, 3).mean((3, 5, 6)))
        mse.append((delta * delta).mean((2, 3, 4)))
    return {
        "tile_error": np.stack(bias, axis=1),
        "mse": np.stack(mse, axis=1),
        "target_spectral": spec,
        "label": np.asarray(data["script"], dtype=np.int64),
    }


def preprocessing(train):
    raw = design(train)
    return {"mean": raw.mean(0), "sd": np.maximum(raw.std(0), 1e-5)}


def normalize(raw, mean, sd):
    return np.clip((raw - mean) / sd, -5, 5)


def paired(x, label):
    # Order the hidden-letter version first and the disclosed version second.
    n = len(x)
    cue = np.concatenate((np.zeros(n), 2.0 * label - 1))
    return np.concatenate(
        (
            np.tile(x, (2, 1, 1)),
            np.broadcast_to(cue[:, None, None], (2 * n, x.shape[1], 1)),
        ),
        axis=-1,
    )


def render(obs, index, letter, logit, spec, residual):
    """Render 8kHz speech and 5 RGB frames. Final score uses actual bytes."""
    if obs.mask != index or not np.isin(letter, (-1, 0, 1)).all():
        raise ValueError("bad grant or disclosure")
    if not all(np.isfinite(a).all() for a in (logit, spec, residual)):
        raise ValueError("invalid model output")
    words = np.where(letter == 0, logit > 0, letter == 1).astype(np.uint8)
    phase, current = bands(obs.audio[:, -4:])
    rms = np.expm1(current) / 20
    # Preserve visible phases. For entirely silent bands only, use alternating
    # signs of unit magnitude instead of looking up any target phase.
    unit = phase / np.maximum(rms[:, :, BANDS], 1e-14)
    unit = np.where(rms[:, :, BANDS] > 1e-14, unit, 1 - 2 * (np.arange(401) % 2))
    magnitude = np.expm1(np.clip(spec, 0, 10)) / 20
    wave = np.fft.irfft(unit * magnitude[:, :, BANDS], n=800, axis=2)
    pcm = np.rint(wave * 32768).clip(-32768, 32767).astype("<i2")
    delta = residual.repeat(4, axis=2).repeat(4, axis=3)
    frames = (
        np.rint(obs.visual[:, -1, None].astype(float) + 255 * delta[:, :, :, :, None])
        .clip(0, 255)
        .astype("u1")
    )
    return Outputs(words, pcm, frames[:, 1:], frames[:, 0], np.empty(0), np.empty(0))


def panel(root, path):
    if path.exists():
        raise ValueError("refusing to overwrite")
    coverage = roster(root, GROUPS["train"])
    tr = load(root, GROUPS["train"])
    prec = preprocessing(tr)
    x = normalize(design(tr), **prec)
    terms = training_terms(tr)
    with path.open("xb") as f:
        np.savez(f, x=paired(x, terms["label"]), **prec, **terms)
    print(coverage, x.shape, terms["tile_error"].shape)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    panel(args.root, args.path)
