"""One initial information set, three purchased sets, and cut-off target moments."""

import numpy as np
import torch
from blend_rule import sample_weights
from media import Observation, bands, features

from roster import TEXT

T = torch.float64
WORDS = tuple(TEXT.values())
ALPHA = tuple(sorted({v[0] for v in WORDS}))
LETTER = np.asarray([ALPHA.index(v[0]) for v in WORDS])
WHITELIST = np.equal.outer(np.arange(len(ALPHA)), LETTER)


def observe(raw, mask):
    if type(mask) is not int or mask not in (0, 1, 2, 3):
        raise ValueError("channel availability")
    return Observation(
        raw["wav"][:, : 16 if mask & 1 else 12],
        raw["frames"][:, : 16 if mask & 2 else 12],
        raw["frames"][:, 11],
        np.zeros(len(raw["wav"]), dtype=int),
        mask,
    )


def design(raw):
    return np.stack([features(observe(raw, i)) for i in range(4)], 1)


def normal(train):
    raw = design(train)
    return raw.mean(0), np.maximum(raw.std(0), 1e-5)


def visible(raw, stats):
    mean, sd = stats
    if mean.shape != (4, 256) or sd.shape != mean.shape or np.min(sd) < 1e-5:
        raise ValueError("standardization")
    return np.clip((design(raw) - mean) / sd, -5, 5)


def conditioned(x, letters):
    if (
        x.shape != (len(letters), 4, 256)
        or letters.dtype.kind not in "iu"
        or not np.isin(letters, [-1, *range(len(ALPHA))]).all()
    ):
        raise ValueError("invalid cue")
    present = letters >= 0
    cue = np.equal.outer(letters, np.arange(len(ALPHA))).astype(np.float64)
    allowed = np.where(present[:, None], WHITELIST[letters], True)
    return np.concatenate(
        (x, np.broadcast_to(cue[:, None, :], (len(x), 4, 4))), axis=2
    ), allowed


def paired(raw, stats):
    # Each disclosed letter belongs to the user-visible input. Only the evaluation
    # harness derives it from the label. Inference accepts the letter directly.
    x = visible(raw, stats)
    n = len(x)
    return conditioned(
        np.tile(x, (2, 1, 1)), np.r_[np.full(n, -1), LETTER[raw["script"]]]
    )


def moments(raw):
    f = raw["frames"]
    n = len(f)
    y = f[:, [20, 16, 17, 18, 19]].astype(float) / 255
    locals_ = []
    mse = []
    for slot in (11, 15):
        error = f[:, slot, None].astype(float) / 255 - y
        locals_.append(error.reshape(n, 5, 8, 4, 8, 4, 3).mean((3, 5, 6)))
        mse.append((error**2).mean((2, 3, 4)))
    return {
        "tile": np.stack(locals_, axis=1),
        "mse": np.stack(mse, axis=1),
        "target": bands(raw["wav"][:, 16:20])[1],
        "label": raw["script"],
    }


def batch(raw, stats):
    x, allowed = paired(raw, stats)
    pieces = [
        moments({k: raw[k][i : i + 96] for k in ("frames", "wav", "script")})
        for i in range(0, len(raw["script"]), 96)
    ]
    block = {k: np.concatenate([p[k] for p in pieces]) for k in pieces[0]}
    arrays = {k: np.concatenate((a, a)) for k, a in block.items()}
    arrays.update(x=x, allowed=allowed, prob=sample_weights(np.tile(raw["actor"], 2)))
    if not all(len(v) == len(x) and np.isfinite(v).all() for v in arrays.values()):
        raise ValueError("invalid batch")
    if not allowed[np.arange(len(x)), arrays["label"]].all():
        raise ValueError("wrong letter")
    dtype = {"allowed": torch.bool, "label": torch.long}
    return {k: torch.as_tensor(v, dtype=dtype.get(k, T)) for k, v in arrays.items()}


def piece(data, rows):
    return {k: x[rows] for k, x in data.items()}
