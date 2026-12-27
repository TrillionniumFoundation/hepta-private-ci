"""Subject-balanced GRID training data and explicit information restrictions."""
from pathlib import Path
import json
import numpy as np
import torch
from av_data import weights
from resource_opt import require
from spoken_panel import confirm, fetch
from spoken_source import references, SPLIT
from syntax_law import grammar

MODES = ("all", "text", "valid", "silent", "blind", "implicit")
BODIES = ("leak", "centered", "gru")
PHYS = ((0, 64), (64, 80), (80, 144))


def load(root, stage):
    meta = confirm(root, stage)
    refs = references(root)
    parts = []
    for i in SPLIT[stage]:
        d, _ = fetch(root, i, refs, True)
        x = np.concatenate((d["x"], d["valid"], d["band"].reshape(-1, 8, 64)), 2)
        parts.append((x.astype(np.float32), d["y"], np.full(len(x), i, int)))
    x, y, ids = (np.concatenate(z) for z in zip(*parts))
    require(x.shape == (len(ids), 8, 179) and len(x) == meta["counts"]["paired"], "input")
    first, colors, target = grammar().panel(x, y)
    return dict(x=x, y=y[:, 216:].astype(np.float32), first=first, colors=colors, target=target,
                text=y[:, :216].reshape(-1, 8, 27).argmax(2), ids=ids, w=weights(ids))


def mask(kind):
    require(kind in MODES, "visible channels")
    visible = np.zeros(179, bool)
    visible[:27] = True
    if vision(kind):
        visible[27:91] = True
        visible[95:111] = True
    if kind in ("all", "blind", "implicit"):
        visible[91:95] = True
        visible[115:] = True
    if kind not in ("text", "implicit"):
        visible[111:115] = True
    return visible


def vision(kind):
    return kind in ("all", "silent", "implicit")


def anchor(x, prior, available):
    # The final two returns are dated sequences, so repeat the 16 current motion pixels four times.
    a = np.broadcast_to(prior, (len(x), 4, 144)).copy()
    if available:
        for t, end in enumerate((4, 5, 6, 8)):
            a[:, t, :64] = x[:, end-1, 27:91]
            a[:, t, 80:] = np.tile(x[:, :end, 95:111].mean(1), (1, 4))
    return a


def prepare(train):
    x, y, w = train["x"], train["y"], train["w"]
    prior = w @ y
    center = np.einsum("i,itj->j", w, x)/8.
    var = np.einsum("i,itj,itj->j", w, x, x)/8.-center**2
    scales = {}
    for key, available in (("visible", True), ("absent", False)):
        v = anchor(x, prior, available)-y[:, None]
        scales[key] = [float(w @ (v[:, :, l:r]**2).mean((1, 2))) for l, r in PHYS]
        require(min(scales[key]) > 1.e-10, "physical scale")
    return dict(prior=prior.tolist(), center=center.tolist(), std=np.sqrt(var.clip(1.e-4)).tolist(), scales=scales)


def draws(ids, seed, steps, batch):
    subject, starts, count = np.unique(ids, return_index=True, return_counts=True)
    require(np.array_equal(np.repeat(subject, count), ids), "group order")
    rng = np.random.default_rng(seed)
    i = rng.integers(len(subject), size=(steps, batch))
    return starts[i]+rng.integers(count[i])


def tensors(panel):
    return {k: torch.from_numpy(v) for k, v in panel.items() if k in ("x", "y", "colors", "target")}
