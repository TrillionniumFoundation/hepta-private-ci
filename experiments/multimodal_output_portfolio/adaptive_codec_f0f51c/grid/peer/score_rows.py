"""Counterfactual grading only. The actual service buys and reads one path."""

from dataclasses import dataclass

import numpy as np
from scipy.special import softmax

import grading
import packet
import receiver


def evidence(raw, ids, cue, seen):
    if seen not in (0, 1, 2, 3) or len(ids) != len(cue):
        raise ValueError("inputs")
    return receiver.Visible(
        tuple(receiver.PROMPTS[q] for q in cue),
        raw["audio"][ids, :4],
        raw["video"][ids, :4],
        raw["audio"][ids, 4:7] if seen & 1 else None,
        raw["video"][ids, 4:7] if seen & 2 else None,
    )


def proxy(cue, target, ref, heads):
    p = softmax(heads.logits, axis=-1)[np.arange(len(cue)), target.requested]
    spectral = np.mean((heads.sound - grading.spectrum(target.pcm)) ** 2, axis=(1, 2))
    change = np.repeat(np.repeat(heads.residual, 4, axis=2), 4, axis=3)
    pixel = (ref[:, None].astype(float) - target.rgb) / 255 + change[..., None]
    error = np.mean(pixel**2, axis=(2, 3, 4)) / 0.0025
    return np.column_stack(
        (p, 1 / (1 + error[:, -1]), 1 / (1 + spectral), 1 / (1 + error[:, :15].mean(1)))
    )


@dataclass(frozen=True)
class Panel:
    quality: np.ndarray
    continuous: np.ndarray
    bytes: np.ndarray | None
    copy: np.ndarray | None
    words: np.ndarray


def blocks(n, size):
    for lo in range(0, 2 * n, size):
        j = np.arange(lo, min(lo + size, 2 * n))
        yield j, j // 2, j % 2


def grade(raw, model, kind, norm, *, files, compare=False, size=32):
    if type(files) is not bool or type(compare) is not bool:
        raise ValueError("grading mode")
    n = 2 * len(raw["audio"])
    scored = np.empty((n, 4, len(grading.FIELDS)))
    soft = np.empty((n, 4, 4))
    sizes = np.empty((n, 4, 4), dtype=np.int64) if files else None
    copied = np.empty_like(scored) if compare else None
    words = np.empty((n, 4), dtype=np.int64)
    for j, ids, cue in blocks(n // 2, size):
        for state in range(4):
            view = evidence(raw, ids, cue, state)
            heads = receiver.forward(model, kind, norm, view)
            offered = packet.render(view, heads)
            if files:
                actual, sizes[j, state] = packet.recover(cue, offered)
            else:
                actual = offered
            words[j, state] = actual.word
            # Request IDs, rows, filenames and future material are not encoder inputs.
            target = grading.Future.from_bank(raw, ids, cue)
            soft[j, state] = proxy(cue, target, view.history[1], heads)
            scored[j, state] = grading.scores(actual, target)
            if compare:
                copied[j, state] = grading.scores(
                    packet.reference(view, actual.word), target
                )
    return Panel(scored, soft, sizes, copied, words)
