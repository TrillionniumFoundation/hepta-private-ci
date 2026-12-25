"""Matched-width training and direct writes, plus paired errors on a fixed test set."""

import json
import copy
import math
from pathlib import Path
import torch
from torch import nn
from torch.nn import functional as F
import numpy as np
from cell import BIAS, GAIN, channels
from data import tensors
from study import recurrent, ridge, stamp
from spatial import local_channels
from gpu import image_data


def logistic():
    with torch.enable_grad():
        t = torch.tensor(0.65, dtype=torch.float64, requires_grad=True)
        params = []
        for price in channels(t)[:2]:
            derivative = torch.autograd.grad(price, t, retain_graph=True)[0].item()
            p = price.item()
            params.append((math.log(p / (1 - p)), derivative / (p * (1 - p))))
    return params


CURVES = logistic()


def substitute(h):
    b = a = torch.full_like(h[0], 0.5)
    out = []
    for v in h.unbind(0):
        x = BIAS - v - GAIN * b
        c, p = [torch.sigmoid(base + slope * (x - 0.65)) for base, slope in CURVES]
        f = channels(x)[2]
        b = 0.25 * b + 0.75 * (3 * c + 9 * p + 4 * a * f) / 16
        a = 0.5 + 0.5 * a - a * f
        out.append(6 * (b - 0.375))
    return torch.stack(out)


class SharedScale(nn.Module):
    def __init__(self, mode):
        super().__init__()
        self.mode = mode
        if mode == "dense":
            self.hidden = nn.Linear(8 * 72, 42)
            self.head = nn.Linear(42, 10)
        elif mode == "attention":
            self.hidden = nn.Linear(72, 32)
            self.pos = nn.Parameter(torch.randn(8, 1, 32) * 0.2)
            self.block = nn.TransformerEncoderLayer(
                32, 4, 238, dropout=0.0, activation="gelu", norm_first=True
            )
            self.head = nn.Linear(256, 10)
        else:
            self.hidden = nn.Linear(72, 80)
            self.head = nn.Linear(1920, 10)
            self.register_buffer(
                "scales", torch.tensor([0.18, 0.55, 1.3]).reshape(1, 1, 3, 1)
            )

    def encode(self, x):
        if self.mode == "dense":
            return F.gelu(self.hidden(x.flatten(1)))
        z = self.hidden(x.transpose(0, 1))
        if self.mode == "attention":
            return self.block(z + self.pos).transpose(0, 1).flatten(1)
        u = z.unsqueeze(2) * self.scales
        if self.mode == "static":
            h = torch.cat([recurrent(i[None], "dual") for i in u.unbind()])
        elif self.mode == "logistic":
            h = substitute(u)
        else:
            h = recurrent(u, self.mode)
        return h.permute(1, 2, 0, 3).flatten(1)

    def forward(self, x):
        return self.head(self.encode(x))


def rank_scores(pred, labels):
    return float((pred.argmax(1) == labels).double().mean()), -float(
        (pred - F.one_hot(labels, 10)).square().mean()
    )


@torch.no_grad()
def init_full(net, train, valid):
    x, l = train
    v, vl = valid
    y = F.one_hot(l, 10).to(x)
    h = torch.arange(8, device=x.device, dtype=x.dtype)
    basis = torch.cos((h[:, None] + 0.5) * (torch.pi / 8) * h)
    codes = (
        (basis[:, None, :, None] * (y - y.mean(0))[None, :, None, :])
        .flatten(0, 1)
        .flatten(1)
    )
    u = x.transpose(0, 1).flatten(0, 1)
    w, b = ridge(u, codes, 0.04)
    sd = (u @ w).std(0, unbiased=False).clamp_min(1.0e-5)
    net.hidden.weight.copy_((w / sd).T)
    net.hidden.bias.copy_(b / sd)
    z = net.encode(x)
    mu = z.mean(0)
    sd = z.std(0, unbiased=False).clamp_min(0.05)
    z = (z - mu) / sd
    gram = z.T @ z / len(x)
    rhs = z.T @ (y - y.mean(0)) / len(x)
    best = None
    features = net.encode(v)
    for lam in (0.001, 0.01, 0.1, 1.0):
        mat = gram.clone()
        mat.diagonal().add_(lam)
        q = torch.linalg.solve(mat, rhs) / sd[:, None]
        bias = y.mean(0) - mu @ q
        score = rank_scores(features @ q + bias, vl)
        if best is None or score > best[0]:
            best = (score, lam, q, bias)
    _, lam, q, bias = best
    net.head.weight.copy_(q.T)
    net.head.bias.copy_(bias)
    return lam


def measure(parts, mode, method, seed, epochs):
    (x, y), (v, vy), (test, labels) = parts
    torch.manual_seed(seed)
    rng = torch.Generator(device=x.device).manual_seed(seed + 500)
    net = SharedScale(mode).to(x.device)
    if x.is_cuda:
        torch.cuda.reset_peak_memory_stats()
    start = stamp(x.device)
    best = None
    trace = []

    @torch.no_grad()
    def consider(i):
        nonlocal best
        rank = rank_scores(net(v), vy)
        if best is None or rank > best[0]:
            best = (rank, i, copy.deepcopy(net.state_dict()))
        trace.append([i, round(rank[0], 7), round(stamp(x.device) - start, 6)])

    penalty = None
    if method != "bp":
        penalty = init_full(net, parts[0], parts[1])
        consider(0)
    if method != "write":
        opt = torch.optim.AdamW(
            net.parameters(), lr=0.003 if method == "bp" else 0.0006, weight_decay=0.001
        )
        target = F.one_hot(y, 10).to(x)
        for i in range(1, epochs + 1):
            for b in torch.randperm(len(x), generator=rng, device=x.device).split(1024):
                opt.zero_grad(set_to_none=True)
                F.mse_loss(net(x[b]), target[b]).backward()
                torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
                opt.step()
            consider(i)
    sec = stamp(x.device) - start
    peak = torch.cuda.max_memory_allocated() if x.is_cuda else None
    net.load_state_dict(best[2])
    with torch.no_grad():
        hit = (net(test).argmax(1) == labels).cpu().numpy()
    return dict(
        mode=mode,
        method=method,
        seed=seed,
        penalty=penalty,
        curve=trace,
        accuracy=float(hit.mean()),
        epoch=best[1],
        seconds=sec,
        peak=peak,
        parameters=sum(p.numel() for p in net.parameters()),
    ), hit


def panel_matched(cache=None):
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    if cache is None:
        raw, y, order = image_data(raw_data=True)
    else:
        import hashlib

        if (
            hashlib.sha256(cache.read_bytes()).hexdigest()
            != "731c5ac602752760c8e48fbffcf8c3b850d9dc2a2aedcf2cc48468fc17b673d1"
        ):
            raise ValueError("unexpected MNIST archive")
        with np.load(cache, allow_pickle=False) as files:
            raw = torch.from_numpy(np.concatenate((files["x_train"], files["x_test"])))
            y = np.concatenate((files["y_train"], files["y_test"])).astype(np.int64)
        order = np.random.default_rng(8283).permutation(60000)
    x = torch.cat([local_channels(batch) for batch in raw.split(2000)])
    parts = tensors(
        x.numpy(), y, [order[:55000], order[55000:], np.arange(60000, 70000)]
    )
    if cache is None:
        parts = [(u.cuda(), v.cuda()) for u, v in parts]
    arms = [
        (m, "write")
        for m in (
            "dual",
            "static",
            "tanh",
            "lif",
            "logistic",
            "no_put",
            "no_call",
            "no_reset",
        )
    ]
    arms += [(m, "bp") for m in ("dual", "tanh", "lif", "attention", "dense")]
    arms += [("dual", "hybrid")]
    for m, k in arms:
        measure([(u[:500], v[:500]) for u, v in parts], m, k, 87, 1)
    data = []
    for seed in (701, 702, 703):
        records = {}
        for i in np.random.default_rng(seed).permutation(len(arms)):
            m, k = arms[i]
            row, hit = measure(parts, m, k, seed, 8)
            print(seed, m, k, row["accuracy"], round(row["seconds"], 4), flush=True)
            records[m, k] = row, hit
        direct = records["dual", "write"][1]
        for row, hit in records.values():
            row.update(
                direct_only=int((direct & ~hit).sum()),
                other_only=int((hit & ~direct).sum()),
            )
            data.append(row)
    Path("gpu.json" if cache is None else "matched_cpu.json").write_text(
        json.dumps(
            dict(
                device=torch.cuda.get_device_name() if cache is None else "cpu",
                torch=torch.__version__,
                curves=CURVES,
                rows=data,
            ),
            allow_nan=False,
            separators=(",", ":"),
        )
    )


if __name__ == "__main__":
    import sys

    panel_matched(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
