"""Exact nine-sentence expectation and differentiable continuations for admitted paths."""

import numpy as np
import torch
from torch.nn import functional as F

from generator import VISUAL
from policy_tree import FEE, FROM, PATHS


def allowed_logits(logits, mask):
    if logits.shape != mask.shape or mask.dtype != torch.bool or not mask.any(1).all():
        raise ValueError("no admissible sentence")
    return logits.masked_fill(~mask, -torch.inf)


def qualities(out, batch):
    n = len(batch["x"])
    vectors = []
    slots = []
    losses = []
    for row, node, logit, spec, delta in out:
        target = batch["label"][row]
        masked = allowed_logits(logit, batch["allowed"][row])
        ce = F.cross_entropy(masked, target, reduction="none")
        audio = (spec - batch["target"][row]).square().mean((1, 2))
        bit = np.asarray(VISUAL)[node]
        m = batch["mse"][row, bit]
        bx = batch["tile"][row, bit]
        visual = m + (delta * (delta + 2 * bx)).mean((2, 3))
        if visual.detach().min() < -1e-12:
            raise ArithmeticError("negative MSE")
        q = torch.stack(
            (
                torch.exp(-ce),
                1 / (1 + visual[:, 0] / 0.0025),
                1 / (1 + audio),
                1 / (1 + visual[:, 1:].mean(1) / 0.0025),
            ),
            1,
        )
        vectors.append(q)
        losses.append(ce + 0.5 * audio + 0.5 * torch.log1p(visual / 0.0025).mean(1))
        slots.append(row * len(PATHS) + node)
    flat = torch.as_tensor(np.concatenate(slots), device=batch["x"].device)
    if len(torch.unique(flat)) != len(flat):
        raise ValueError("repeated path")
    result = (
        batch["x"]
        .new_zeros((n * len(PATHS), 4))
        .index_copy(0, flat, torch.cat(vectors))
        .view(n, len(PATHS), 4)
    )
    supervised = None
    if len(flat) == n * len(PATHS):
        supervised = (
            batch["x"]
            .new_zeros(len(flat))
            .index_copy(0, flat, torch.cat(losses))
            .view(n, len(PATHS))
            .mean(1)
        )
    return result, supervised


def actions(q):
    if q.ndim != 3 or q.shape[1:] != (5, 4):
        raise ValueError("quality layout")
    p, pic, audio, video = (q[:, FROM[:, k], k] for k in range(4))
    wrong = (pic + audio + video) / 8 - q.new_tensor(FEE)
    right = wrong + 0.125 + 0.5 * torch.minimum(pic, torch.minimum(audio, video))
    return -0.25 * torch.lerp(torch.expm1(-4 * wrong), torch.expm1(-4 * right), p)


def continuous(model, batch, active=None):
    q, sup = qualities(model(batch["x"], active), batch)
    return actions(q), sup
