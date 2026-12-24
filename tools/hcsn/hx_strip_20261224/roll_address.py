"""Paired landmark learning without byte or addressing supervision at inference."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import random
from time import process_time as clock

import torch
from torch import nn
import torch.nn.functional as F

from quality import SEEDS
from roll_cell import equilibrium, table, evaluate
from roll_native import native, binary
import numpy as np

BP = ("roll", "lif", "tanh", "attention")
DIRECT = ("write_roll", "write_tanh", "raw")
T = 8


class Encoder(nn.Module):
    def __init__(self, n, mode):
        super().__init__()
        self.mode = mode
        self.blocks = nn.ModuleList([nn.Linear(n, 24), nn.Linear(24, 24)])
        self.head = nn.Linear(192, 16)
        tab = table()
        q, _ = equilibrium(tab)
        self.scale = (
            float(abs(0.085 * (1 - 2 * q) * evaluate(tab, np.array(0.2), True)[1]))
            if mode == "roll"
            else 1.0
        )

    def forward(self, x):
        for layer in self.blocks:
            x = native(layer(x), mode=self.mode)[0] / self.scale
        return self.head(x.flatten(1))


class Attention(nn.Module):
    def __init__(self, n):
        super().__init__()
        self.projection = nn.Linear(n, 16)
        self.position = nn.Parameter(0.1 * torch.randn(1, 8, 16))
        self.block = nn.TransformerEncoderLayer(
            16, 4, 19, dropout=0.0, activation="gelu", batch_first=True
        )
        self.head = nn.Linear(8 * 16, 16)

    def forward(self, x):
        return self.head(self.block(self.projection(x) + self.position).flatten(1))


def pair(x, mode):
    return nn.ModuleList(
        [Attention(a.size(-1)) if mode == "attention" else Encoder(a.size(-1), mode) for a in x]
    )


def fit(x, mode, seed, epochs=18):
    from retrieval import embed

    torch.manual_seed(seed)
    enc = pair(x, mode)
    opt = torch.optim.AdamW(enc.parameters(), lr=0.004, weight_decay=0.01)
    rng = torch.Generator().manual_seed(seed + 333)
    losses = []
    for _ in range(epochs):
        error = 0.0
        for ids in torch.randperm(len(x[0]), generator=rng).split(28):
            opt.zero_grad(set_to_none=True)
            a, v = [embed(net, arr[ids]) for net, arr in zip(enc, x)]
            s = a @ v.transpose(1, 2) / 0.1
            label = torch.arange(6).repeat(len(ids))
            loss = sum(F.cross_entropy(z.reshape(-1, 6), label) for z in [s, s.transpose(1, 2)]) / 2
            loss.backward()
            opt.step()
            error += float(loss.detach()) * len(ids)
        losses.append(error / len(x[0]))
    return enc.eval(), dict(loss=losses)


@torch.no_grad()
def write(x, method):
    from retrieval import canonical

    if method == "raw":
        enc = nn.ModuleList([nn.Sequential(nn.Flatten(), nn.Linear(T * a.size(-1), 16)) for a in x])
        heads = [a[1] for a in enc]
    else:
        mode = method.removeprefix("write_")
        enc = pair(x, mode)
        heads = [a.head for a in enc]

    def transfer(layer, a, w):
        layer.weight.copy_(w.T)
        layer.bias.copy_(-a.flatten(0, -2).double().mean(0) @ w)

    checks = []
    for i in range(0 if method == "raw" else 2):
        W, _, meta = canonical([a.double() for a in x], 24, True)
        output = []
        for p, a, w in zip(enc, x, W):
            layer = p.blocks[i]
            transfer(layer, a, 0.65 * w)
            y = native(layer(a.flatten(0, 1)), mode=mode)[0] / p.scale
            output.append(y.unflatten(0, a.shape[:2]))
        x = output
        checks.append(meta)
    data = [a.flatten(2).double() for a in x]
    W, S, meta = canonical(data, 16, True)
    for layer, a, w in zip(heads, data, W):
        transfer(layer, a, w * S.sqrt())
    checks.append(meta)
    return enc.eval(), dict(residual=max(max(z["orthogonality"]) for z in checks))


def identities(n):
    # A and V have unrelated permutations. Do not supply these labels to the networks.
    rng = np.random.default_rng(49391)
    return [torch.from_numpy(rng.normal(size=(n, 6)).argsort(1)) for _ in range(2)]


def fit_held(train, held, method, seed):
    from retrieval import embed

    start = clock()
    enc, stats = fit(train, method, seed) if method in BP else write(train, method)
    fit_sec = clock() - start
    start = clock()
    with torch.no_grad():
        a, v = [embed(net, arr) for net, arr in zip(enc, held)]
        scores = (a @ v.transpose(1, 2)).contiguous()
        assert torch.isfinite(scores).all()
        query = clock() - start
    return scores.numpy(), dict(
        method=method,
        weights=sum(p.numel() for p in enc.parameters()),
        sha=sha256(scores.numpy().tobytes()).hexdigest(),
        fit=fit_sec,
        query=query,
        **stats,
    )


def measure(index):
    from retrieval import inputs

    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(1)
    binary()
    x, g, u, ref = inputs()
    y = identities(int((g > 0).sum()))
    train = [a[g == 0] for a in x]
    held = [a[g > 0][torch.arange(len(idx))[:, None], idx] for a, idx in zip(x, y)]
    for method in BP:
        fit([a[:8] for a in train], method, 11, 1)
    write([a[:12] for a in train], "write_roll")
    modes = list(DIRECT if index == 5 else BP)
    seed = None if index == 5 else SEEDS[index]
    random.Random(3188 + index).shuffle(modes)
    folder = Path("roll_cache")
    folder.mkdir(exist_ok=True)
    data = {}
    for mode in modes:
        scores, row = fit_held(train, held, mode, seed)
        np.save(folder / f"address_{index}_{mode}.npy", scores, allow_pickle=False)
        data[mode] = row
        print(index, mode, row["weights"], round(row["fit"], 4), flush=True)
    doc = dict(
        index=index,
        seed=seed,
        group=g[g > 0].tolist(),
        actor=u[g > 0].tolist(),
        inputs=ref,
        models=data,
    )
    Path(f"roll_keys_{index}.json").write_text(json.dumps(doc, allow_nan=False) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("index", type=int, choices=range(6))
    measure(p.parse_args().index)
