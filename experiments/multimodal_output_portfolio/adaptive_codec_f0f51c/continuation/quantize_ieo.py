"""Immutable audio phase, shared template or entitled anchor, and hard output scores."""

import hashlib
import importlib.util
from pathlib import Path

import numpy as np
import outcome
import torch
from generator import VISUAL
from media import BANDS, Outputs, scores
from nine_data import T

from build_inputs import WORDS, inputs, labels


def phases():
    rng = np.random.default_rng(381520)
    initial = np.fft.rfft(rng.standard_normal((4, 800)), axis=-1)
    unit = initial / np.abs(initial)
    if not np.array_equal(unit[:, [0, -1]].imag, np.zeros((4, 2))):
        raise ArithmeticError("real endpoints")
    unit.setflags(write=False)
    return unit


PHASE = phases()


def codec():
    spec = importlib.util.spec_from_file_location("ieo_outcome", outcome.__file__)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.SENTENCES = WORDS
    return module


FILES = codec()


def render(pred, template, picture=None):
    logit, spec, offset = pred
    n = len(logit)
    if (
        logit.shape != (n, 4)
        or spec.shape != (n, 4, 16)
        or offset.shape != (n, 5, 8, 8)
        or not all(torch.isfinite(v).all() for v in pred)
    ):
        raise ValueError("invalid output heads")
    if picture is not None and (
        picture.dtype != np.uint8 or picture.shape != (n, 32, 32, 3)
    ):
        raise ValueError("invalid reference")
    if template.shape != (32, 32, 3) or not np.isfinite(template).all():
        raise ValueError("invalid training constant")
    anchor = template[None] if picture is None else picture
    text = logit.argmax(1).cpu().numpy().astype("u1")
    spectrum = np.expm1(spec.detach().cpu().numpy().clip(0, 10)) / 20
    signal = np.fft.irfft(PHASE * spectrum[:, :, BANDS], n=800, axis=-1)
    pcm = np.rint(32768 * signal).clip(-32768, 32767).astype("<i2")
    grid = offset.detach().cpu().numpy().repeat(4, 2).repeat(4, 3)
    rgb = np.rint(anchor[:, None] + 255 * grid[..., None]).clip(0, 255).astype("u1")
    return Outputs(text, pcm, rgb[:, 1:], rgb[:, 0], np.empty(0), np.empty(0))


def signature():
    return {
        "phase": hashlib.sha256(PHASE.tobytes()).hexdigest(),
        "codec": hashlib.sha256(Path(outcome.__file__).read_bytes()).hexdigest(),
        "render": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }


def target(raw, i, y):
    return {"frames": raw["frames"][i], "wav": raw["wav"][i], "script": y}


@torch.no_grad()
def evaluate(raw, model, const, state, chunk=96):
    if state not in ("A", "B"):
        raise ValueError("invalid representation")
    n = len(raw["actor"])
    x = inputs(raw, const)
    y = labels(raw)
    result = np.full((2 * n, 5, 4), np.nan)
    sentences = np.full((2 * n, 5), 255, dtype="u1")
    for start in range(0, 2 * n, chunk):
        pos = np.arange(start, min(2 * n, start + chunk))
        for rows, h, *block in model(torch.tensor(x[pos], dtype=T)):
            ids = pos[rows]
            i = ids % n
            picture = None
            if state == "A":
                picture = raw["frames"][i, 11 + 4 * np.asarray(VISUAL)[h]]
            decoded = render(block, const.template, picture)
            sentences[ids, h] = decoded.script
            result[ids, h] = scores(decoded, target(raw, i, y[ids]))
    if (
        not np.isfinite(result).all()
        or sentences.max() > 3
        or not np.array_equal(result[:, :, 0], sentences == y[:, None])
    ):
        raise ArithmeticError("incomplete scores")
    return result, sentences
