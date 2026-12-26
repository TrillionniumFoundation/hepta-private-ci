"""Train the three output projections under a frozen encoder, physical core and join."""

import hashlib
import time

import numpy as np
import torch
from adjoint import CHUNK, fit_rule, replay
from generator import branches
from nine_data import piece
from torch import nn
from torch.nn import functional as F
from train_nine import RATE, STEPS, optimizer, update

NAMES = ("text", "sound", "pixels")


def group(k):
    prefix = k.split(".")[0]
    return "heads" if prefix in NAMES else "encoder" if prefix == "encoder" else "base"


def identity(model):
    h = {
        name: hashlib.sha256(("ndu.nine.f64.v1." + name + "\0").encode())
        for name in ("base", "encoder", "heads")
    }
    shapes = hashlib.sha256(b"ndu.nine.shapes.v1\0")
    for k, v in sorted(model.state_dict().items()):
        if v.dtype != torch.float64 or not torch.isfinite(v).all():
            raise ValueError("wrong tensor type")
        data = v.detach().cpu().numpy().astype("<f8", copy=False)
        heading = (
            k.encode() + b"\0" + np.asarray([v.ndim, *v.shape], dtype="<u8").tobytes()
        )
        h[group(k)].update(heading)
        h[group(k)].update(data.tobytes())
        shapes.update(heading)
    return {
        "composition": shapes.hexdigest(),
        **{k: s.hexdigest() for k, s in h.items()},
    }


def changed(parent, candidate):
    before = parent.state_dict()
    after = candidate.state_dict()
    if set(before) != set(after):
        raise ValueError("shape keys")
    return sorted(k for k in before if not torch.equal(before[k], after[k]))


def check(parent, candidate):
    diff = changed(parent, candidate)
    if not diff or any(group(k) != "heads" for k in diff):
        raise ValueError("outside head update")
    before = identity(parent)
    after = identity(candidate)
    if {k for k in before if before[k] != after[k]} != {"heads"}:
        raise ValueError("wrong component digest")
    return diff


@torch.no_grad()
def cache(model, batch):
    x = batch["x"]
    result = x.new_zeros((len(x), 5, 64))
    calls = []
    hook = model.join.register_forward_hook(
        lambda layer, inputs, y: calls.append(y.detach())
    )
    try:
        for i in range(0, len(x), CHUNK):
            part = piece(batch, slice(i, i + CHUNK))
            out = model(part["x"])
            used = 0
            for (rows, nodes, *_), features in zip(out, calls, strict=True):
                result[rows + i, nodes] = features
                used += len(rows)
            if used != len(part["x"]) * 5:
                raise ArithmeticError("incomplete cache")
            calls.clear()
    finally:
        hook.remove()
    return {**batch, "x": result}


class Readout(nn.Module):
    def __init__(self, net):
        super().__init__()
        for k in NAMES:
            setattr(self, k, getattr(net, k))

    def forward(self, x, active=None):
        if x.shape != (len(x), 5, 64):
            raise ValueError("invalid cache")
        if active is None:
            active = np.ones((len(x), 5), dtype=bool)
        result = []
        for rows, nodes, _ in branches(active):
            h = x[rows, nodes]
            result.append(
                (
                    rows,
                    nodes,
                    self.text(h),
                    F.softplus(self.sound(h)).reshape(-1, 4, 16),
                    0.12 * self.pixels(h).tanh().reshape(-1, 5, 8, 8),
                )
            )
        return tuple(result)


def restricted(model):
    for k, t in model.named_parameters():
        t.requires_grad_(group(k) == "heads")
    readout = Readout(model)
    if sum(p.numel() for p in readout.parameters()) != 393 * 65:
        raise ValueError("unexpected number of head parameters")
    return readout


def learn(module, stored, law, arm, steps=STEPS):
    if arm not in ("E", "S") or not 1 <= steps <= STEPS:
        raise ValueError("invalid trial")
    opt = optimizer(module, RATE)
    rows = []
    start = time.perf_counter()
    for i in range(steps + 1):
        opt.zero_grad(set_to_none=True)
        _, _plan, u, w, rec = fit_rule(module, stored, law, arm)
        if i < steps:
            rec.update(replay(module, stored, arm, w, u))
            rec["norm"] = update(module, opt)
        rows.append(rec)
    return {"steps": rows, "wall": time.perf_counter() - start}
