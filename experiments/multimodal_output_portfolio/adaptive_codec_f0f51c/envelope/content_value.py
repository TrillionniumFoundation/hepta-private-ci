"""Differentiable utility of 82 portfolio actions. No hard text or pixel straight-through."""

import numpy as np
import torch
from blend_rule import sample_weights
from curves import FEE, GRID, STEPS
from joint import T
from torch.nn import functional as F


def attach(batch, raw):
    gap = (raw["frames"][:, 19].astype(float) - raw["frames"][:, 15]) / 255
    gap2 = np.mean(gap**2, axis=(1, 2, 3))
    if len(batch["x"]) != 2 * len(gap2):
        raise ValueError("expected paired training panel")
    return {
        **batch,
        "gap2": torch.tensor(np.tile(gap2, 2), dtype=T),
        "prob": torch.tensor(sample_weights(np.tile(raw["actor"], 2)), dtype=T),
    }


def generate(model, x):
    _, st, pre = model.begin(x[:, 0])
    grant = torch.full((len(x),), 2, device=x.device, dtype=torch.long)
    _, post = model.resume(st, grant, x[:, 2])
    return pre[0], pre[1], pre[2], post[2]


def visual(before, after, batch):
    """The MSE of every mixture from three quadratic coefficients for each frame."""
    m0, m1 = (batch["mse"][:, i] for i in (0, 2))
    b0, b1 = (batch["tile_error"][:, i] for i in (0, 2))

    def loss(offset, bias, moment):
        return moment + (offset * (offset + 2 * bias)).mean((2, 3))

    a = loss(before, b0, m0)
    b = loss(after, b1, m1)
    d = loss(after - before, b1 - b0, batch["gap2"][:, None])
    w = torch.arange(STEPS + 1, device=a.device, dtype=a.dtype) / STEPS
    return (1 - w) * a[:, :, None] + w * b[:, :, None] - w * (1 - w) * d[:, :, None]


def values(pred, batch):
    logits, spectral, before, after = pred
    err = visual(before, after, batch)
    if err.detach().min() < -1e-12:
        raise ValueError("invalid visual loss")
    image = 1 / (1 + err[:, 0] / 0.0025)
    video = 1 / (1 + err[:, 1:].mean(1) / 0.0025)
    ae = (spectral - batch["target_spectral"]).square().mean((1, 2))
    sound = 1 / (1 + ae[:, None])
    hidden = batch["x"][:, 0, -1] == 0
    target = batch["label"]
    p = torch.where(
        hidden, ((2 * target - 1) * logits).sigmoid(), torch.ones_like(logits)
    )
    index = np.vstack(([0, 0], GRID))
    i, v = image[:, index[:, 0]], video[:, index[:, 1]]
    price = logits.new_tensor(np.r_[0.0, FEE])
    wrong = (sound + i + v) / 8 - price
    right = wrong + 0.125 + 0.5 * torch.minimum(sound, torch.minimum(i, v))
    u = -0.25 * torch.lerp(torch.expm1(-4 * wrong), torch.expm1(-4 * right), p[:, None])
    weights = batch["prob"]
    ce = F.binary_cross_entropy_with_logits(logits, target, reduction="none")
    lang = (weights * ce * hidden).sum() / (weights * hidden).sum()
    visual_nll = torch.log1p(err[:, :, [0, STEPS]] / 0.0025).mean((1, 2))
    supervised = lang + 0.5 * torch.dot(weights, ae + visual_nll)
    return u, supervised
