"""Autoregressive next-character test with identical 32-position resets."""

import argparse
import hashlib
import json
import math
import os
import random
import time
from pathlib import Path

import torch
from torch import nn
from torch.nn import functional as F

from model import Encoder


def text():
    raw = Path(os.environ["TINY"]).read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != "86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed"
    ):
        raise ValueError("unexpected Tiny Shakespeare source")
    n = len(raw)
    data = raw[: 8 * n // 10], raw[8 * n // 10 : 9 * n // 10], raw[9 * n // 10 :]
    vocab = {k: i for i, k in enumerate(sorted(set(data[0])))}

    def chunks(segment):
        tokens = torch.tensor([vocab[c] for c in segment])
        return tokens.unfold(0, 33, 32).contiguous()

    return [chunks(d) for d in data], len(vocab)


class CharModel(nn.Module):
    def __init__(self, vocab, mode):
        super().__init__()
        self.attention = mode == "attention"
        width = 16 if self.attention else 24
        self.embed = nn.Embedding(vocab, width)
        if self.attention:
            self.pos = nn.Parameter(0.1 * torch.randn(1, 32, width))
            self.block = nn.TransformerEncoderLayer(width, 2, 24, 0.0, "gelu", batch_first=True)
            self.register_buffer("mask", torch.triu(torch.ones(32, 32, dtype=torch.bool), diagonal=1))
        else:
            self.body = Encoder(width, width=width, mode=mode)
            del self.body.head
        self.head = nn.Linear(width, vocab)

    def forward(self, x):
        v = self.embed(x)
        if self.attention:
            v = self.block(
                v + self.pos[:, : x.shape[1]], src_mask=self.mask[: x.shape[1], : x.shape[1]]
            )
        else:
            for block in self.body.blocks:
                v = self.body.layer(block(v))
        return self.head(v)


def cost(net, r):
    out = net(r[:, :-1])
    return F.cross_entropy(out.flatten(0, 1), r[:, 1:].reshape(-1), reduction="sum")


@torch.no_grad()
def evaluate(net, data):
    net.eval()
    nll = sum(cost(net, batch).item() for batch in data.split(256))
    return nll / (len(data) * 32 * math.log(2))


def run(seed):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    (train, valid, test), k = text()
    r = dict(seed=seed, vocabulary=k, blocks=list(map(len, [train, valid, test])), arms={})
    g = torch.Generator().manual_seed(seed + 133)
    epochs = [torch.randperm(len(train), generator=g).split(128) for _ in range(2)]
    # Add-one smoothed count model. Includes all positions presented to neural arms.
    start = time.process_time()
    counts = (
        1 + torch.bincount((k * train[:, :-1] + train[:, 1:]).flatten(), minlength=k * k)
    ).reshape(k, k)
    lp = (counts / counts.sum(1, keepdim=True)).log2()
    r["count_bpc"] = float(-lp[test[:, :-1], test[:, 1:]].mean())
    r["count_cpu"] = time.process_time() - start
    names = ["hx", "put", "tangent", "lif", "tanh", "attention"]
    random.Random(seed).shuffle(names)
    torch.optim.AdamW([torch.zeros(1, requires_grad=True)])
    for mode in names:
        torch.manual_seed(seed)
        start, tick = time.process_time(), time.perf_counter()
        net = CharModel(k, mode).float()
        opt = torch.optim.AdamW(net.parameters(), lr=0.008, weight_decay=0.01)
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
            opt, sum(map(len, epochs)), eta_min=0.001
        )
        val = []
        for epoch in epochs:
            net.train()
            for idx in epoch:
                opt.zero_grad(set_to_none=True)
                loss = cost(net, train[idx]) / (len(idx) * 32)
                loss.backward()
                nn.utils.clip_grad_norm_(net.parameters(), 1.0, error_if_nonfinite=True)
                opt.step()
                scheduler.step()
            val.append(evaluate(net, valid))
        bpc = evaluate(net, test)
        out = dict(
            validation_bpc=val,
            test_bpc=bpc,
            cpu=time.process_time() - start,
            wall=time.perf_counter() - tick,
            params=sum(p.numel() for p in net.parameters()),
        )
        with torch.no_grad():
            a = valid[:20, :-1].clone()
            b = a.clone()
            b[:, 16:] = (a[:, 16:] + 1) % k
            err = float((net(a)[:, :16] - net(b)[:, :16]).abs().max())
            if err > 1e-6:
                raise ArithmeticError("future leakage")
            out["prefix_difference"] = err
        r["arms"][mode] = out
    return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("seed", type=int)
    print(json.dumps(run(ap.parse_args().seed), allow_nan=False))
