"""Fixed prehistory, scalar nominal wire, paired SHD testing. No validation on a held speaker."""

import argparse
import json
import random
from pathlib import Path
from time import process_time as cpu, perf_counter as wall
from hashlib import sha256

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

import nominal_native as fast
import roll_audio as old
from roll_audio import SEEDS, features, fit, folder, head, project, predict

VARIANTS = {
    "flow0": (0.0, False),
    "flow20": (0.2, False),
    "flow50": (0.5, False),
    "flow80": (0.8, False),
    "undo50": (0.5, True),
}
BASE = ("roll", "ssm", "tanh", "lif")
ATTN = ("tied", "block")
ARMS = (*VARIANTS, *BASE, *ATTN)
JOBS = [(k, m) for k in ARMS for m in ("bp", "both") if m == "bp" or k not in ATTN]


class Speaker(old.SpeakerNet):
    def stage(self, layer, x):
        if self.arm not in VARIANTS:
            return super().stage(layer, x)
        g = 0.02 if layer is self.blocks[0] else -0.02
        return fast.calibrated(layer(x), g, *VARIANTS[self.arm])

    def forward(self, x):
        if self.arm != "tied":
            return super().forward(x)
        # Same 24 x 24 weight and bias budget, split into Q,K and a per-channel residual gate.
        a, b = self.blocks
        h = a(x).tanh()
        q, k = F.linear(h, b.weight).chunk(2, dim=-1)
        r = F.scaled_dot_product_attention(q[:, None], k[:, None], h[:, None], is_causal=True)
        return self.head((h + b.bias.sigmoid() * r[:, 0]).tanh().flatten(1))


class Block(nn.Module):
    def __init__(self, seed):
        super().__init__()
        torch.manual_seed(seed)
        self.front = nn.Linear(70, 24)
        self.pos = nn.Parameter(torch.randn(8, 24) * 0.02)
        self.block = nn.TransformerEncoderLayer(
            24, 4, 96, dropout=0.0, activation="gelu", batch_first=True, norm_first=True
        )
        self.head = nn.Linear(192, 20)
        self.register_buffer("mask", torch.ones(8, 8, dtype=torch.bool).triu(1))

    def forward(self, x):
        h = self.block(self.front(x) + self.pos, src_mask=self.mask, is_causal=True)
        return self.head(h.flatten(1))


def model(k, seed):
    return Block(seed) if k == "block" else Speaker(k, seed)


def setup(x, y, seed):
    start = cpu()
    old.binary()
    old_cost = cpu() - start
    start = cpu()
    fast.binary()
    binary = cpu() - start
    start = cpu()
    for r, _ in VARIANTS.values():
        for g in fast.RATES:
            fast.response(g, r)
    init = cpu() - start
    start = cpu()
    for k in ARMS:
        net = model(k, seed)
        fit(net, x[:64], y[:64], seed, 1)
        if k not in ATTN:
            t, b = project(net, x[:512], y[:512], seed, True)
            if (b.sum(0) > 0).all():
                head(net, t, b, 5)
    return dict(reissue=old_cost, nominal=binary, grid_and_response=init, warmup=cpu() - start)


def study(split, i, root, out):
    torch.set_num_threads(1)
    data = folder(root, i) if split == "fold" else features(root, "bands")
    x, y, e, z, h = data
    seed = SEEDS[i]
    before = setup(x, y, seed)
    print("prepared", split, i, before, flush=True)
    jobs = JOBS.copy()
    random.Random(330901 + seed).shuffle(jobs)
    runs = {}
    for k, m in jobs:
        label = m + "_" + k
        a = wall()
        b = cpu()
        net = model(k, seed)
        if m == "bp":
            history = fit(net, x, y, seed)
        else:
            f, t = project(net, x, y, seed, True)
            head(net, f, t, 5)
            history = []
        dt = cpu() - b
        elapsed = wall() - a
        assert np.isfinite(history).all()
        weights = {key: v.detach().numpy() for key, v in net.state_dict().items()}
        digest = sha256(
            b"".join(k.encode() + b"\0" + weights[k].tobytes() for k in sorted(weights))
        ).hexdigest()
        folder_name = out / "nominal_models"
        folder_name.mkdir(parents=True, exist_ok=True)
        np.savez(folder_name / f"{split}_{i}_{label}.npz", **weights)
        size = sum(p.numel() for p in net.parameters())
        assert size == 6164 or k == "block"
        result = predict(net, e, z, h)
        runs[label] = dict(**result, size=size, model=digest, cpu=dt, wall=elapsed, loss=history)
        print(i, label, size, result["right"], round(dt, 4), flush=True)
    meta = dict(
        split=split,
        index=i,
        seed=seed,
        preparation=before,
        counts=torch.bincount(h, minlength=12).tolist(),
        train=len(x),
        test=len(e),
        order=jobs,
        runs=runs,
    )
    (out / f"nominal_audio_{split}_{i}.json").write_text(json.dumps(meta, allow_nan=False) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("split", choices=("official", "fold"))
    ap.add_argument("index", type=int, choices=range(5))
    args = ap.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    study(args.split, args.index, args.root, args.out)
