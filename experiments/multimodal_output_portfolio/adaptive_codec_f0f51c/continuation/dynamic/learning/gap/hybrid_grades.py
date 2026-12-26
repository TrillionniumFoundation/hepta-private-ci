"""Cross discretization of propagated state with final text, sound and pixel processing."""

import hashlib

import allocation as a
import causal_wire as cw
import empirical as e
import media
import numpy as np
import packet
import state_mux as mux
import torch
from policy_tree import FROM, PATHS
from quantize_ieo import render, target

KEYS = "TAVB"


def block(model, boundaries, anchor, mode, actual, truth, mse, tile, goal):
    inputs = []
    for g, continuous in enumerate(boundaries):
        b = continuous
        if actual:
            if cw.still(mode, g):
                payload = cw.send(b, mode, g, anchor[g][:2])
                b, img, _ = mux.read(anchor["plans"], payload)
                np.testing.assert_array_equal(img, anchor[g][2])
            else:
                b, _ = packet.unpack(cw.send(b, mode, g), "short")
        inputs.append(torch.from_numpy(b))
    states = {}
    samples = []
    hard = []
    scripts = []
    for path in PATHS:
        b = inputs[path[-1] if path else 0]
        if path:
            b = (b + states[path[:-1]]) / 2
        states[path] = model.core.advance(b, 1)[0]
        predictions = model.emit(states[path])
        logits, spec, delta = predictions
        which = 0 if mode == "E" else 1 if mode == "L" and 2 in path else 2
        picture = None if which == 2 else anchor[2 * which][2]
        images = render(predictions, anchor["template"], picture)
        hard.append(media.scores(images, truth))
        scripts.append(images.script)
        error = mse[:, which] + (delta * (delta + 2 * tile[:, which])).mean((2, 3))
        audio = (spec - goal).square().mean((1, 2))
        p = logits.softmax(1)[torch.arange(len(logits)), truth["script"]]
        samples.append(
            torch.stack(
                (
                    p,
                    1 / (1 + error[:, 0] / 0.0025),
                    1 / (1 + audio),
                    1 / (1 + error[:, 1:].mean(1) / 0.0025),
                ),
                1,
            ).numpy()
        )
    return np.stack(samples, 1), np.stack(hard, 1), np.stack(scripts, 1)


@torch.inference_mode()
def produce(model, raw, const, plans, views, data, y, record):
    n = len(y)
    soft = np.empty((2, 3, n, 5, 4))
    hard = np.empty_like(soft)
    scripts = np.full((3, n, 5), 255, dtype=np.uint8)
    for first in range(0, n, 96):
        rows = np.arange(first, min(n, first + 96))
        idx = rows % (n // 2)
        truth = target(raw, idx, y[rows])
        anchor = {"plans": plans, "template": const.template}
        boundaries = [cw.boundary(model, views[0][g][rows], g) for g in range(3)]
        for g in (0, 2):
            kind, code = (x[idx] for x in views[1][g])
            anchor[g] = (kind, code, mux.images(plans, kind, code))
        for actual in (0, 1):
            for k, mode in enumerate(a.MODES):
                s, r, words = block(
                    model,
                    boundaries,
                    anchor,
                    mode,
                    actual,
                    truth,
                    data["mse"][rows],
                    data["tile"][rows],
                    data["target"][rows],
                )
                soft[actual, k, rows] = s
                hard[actual, k, rows] = r
                if actual:
                    scripts[k, rows] = words
    for k, mode in enumerate(a.MODES):
        if (
            hashlib.sha256(hard[1, k].tobytes() + scripts[k].tobytes()).hexdigest()
            != record["materials"][mode]["grades"]
        ):
            raise ArithmeticError("delivery grades")
    return soft, hard


def assemble(pair, mask):
    soft, hard = pair
    state = mask >> 3
    source = np.where(
        np.array([mask & k for k in (1, 4, 2, 4)], dtype=bool), hard[state], soft[state]
    )
    for k in range(3):
        if mask & 1:
            yield np.exp(-4 * e.rewards(source[k])[1])
        else:
            p, img, s, v = (source[k, :, FROM[:, j], j].T for j in range(4))
            wrong = (img + s + v) / 8
            right = wrong + 0.125 + 0.5 * np.minimum(img, np.minimum(s, v))
            yield (1 - p) * np.exp(-4 * wrong) + p * np.exp(-4 * right)


def moment(pair, mask):
    if type(mask) is not int or not 0 <= mask < 16:
        raise ValueError("switches")
    return np.stack(list(assemble(pair, mask)), 1)
