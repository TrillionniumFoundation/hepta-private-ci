"""Interleaved single-thread comparison. Both methods deploy the same 1,125 weights."""

import argparse
import base64
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import random
from time import process_time as clock

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from roll_cross import warm, whole, division
from roll_log import log_pool, LogEncoder
from roll_har import output, info, load, SEEDS, BATCH, EPOCHS
from roll_spatial import arrange
from roll_size import lift, contrast, pick, joint

ARMS = ("roll", "ssm", "tanh")


class SquareActivity(LogEncoder):
    def __init__(self, arm="roll"):
        super().__init__(arm)
        self.head = nn.Identity()
        self.contrasts = nn.ModuleList([nn.Linear(n, k) for n, k in ((128, 1), (256, 2), (48, 2))])
        self.normalized = False
        self.register_buffer("mu", torch.zeros(432), persistent=False)
        self.register_buffer("sd", torch.ones(432), persistent=False)
        assert sum(p.numel() for p in self.parameters()) == 1125

    def statistics(self, x):
        f = self.features(x)
        return f, lift(f, 2), log_pool(x)

    @torch.no_grad()
    def normalize(self, x):
        raw = torch.cat([torch.cat(self.statistics(z), 1) for z in x.split(BATCH)]).double()
        self.mu.copy_(raw.mean(0))
        self.sd.copy_(raw.std(0, correction=0).clamp_min(1e-4))
        self.normalized = True

    @torch.no_grad()
    def fold(self):
        if self.normalized:
            start = 0
            for layer in self.contrasts:
                stop = start + layer.in_features
                a = layer.weight.double() / self.sd[start:stop].double()
                b = layer.bias.double() - a @ self.mu[start:stop].double()
                layer.weight.copy_(a)
                layer.bias.copy_(b)
                start = stop
            self.normalized = False
        return self

    def forward(self, x):
        values = self.statistics(x)
        if self.normalized:
            values = ((torch.cat(values, 1) - self.mu) / self.sd).split((128, 256, 48), 1)

        def prob(layer, z):
            s = layer(z)
            return F.log_softmax(torch.cat([s, torch.zeros_like(s[:, :1])], 1), 1)

        return joint(*(prob(layer, z) for layer, z in zip(self.contrasts, values)))


def payload(net):
    assert not net.normalized
    data = (
        torch.nn.utils.parameters_to_vector(net.parameters())
        .detach()
        .numpy()
        .astype("<f4")
        .tobytes()
    )
    assert len(data) == 4500
    return data


def restore(data, arm="roll"):
    net = SquareActivity(arm)
    if len(data) != 4500:
        raise ValueError("wrong size")
    a = torch.from_numpy(np.frombuffer(data, dtype="<f4").copy())
    if not torch.isfinite(a).all():
        raise ValueError("invalid weight values")
    torch.nn.utils.vector_to_parameters(a, net.parameters())
    return net.eval()


@torch.no_grad()
def direct(split, arm):
    (x, y), (v, z), _ = split
    start = clock()
    net = SquareActivity(arm).eval()
    h, _, _ = arrange(net, x, y, 1)
    f = log_pool(h).double()
    raw = log_pool(x).double()
    valid = output(net, v, features=True).double()
    static = log_pool(v).double()
    active = y < 3
    models = (
        contrast(f, torch.ones_like(active), ~active, 2, 1),
        {2: contrast(f, active, y, 3, 2)},
        {1: contrast(raw, ~active, y - 3, 3, 1)},
    )
    weights, meta = pick(models, valid, static, z, "square")
    for layer, (a, b) in zip(net.contrasts, weights):
        layer.weight.copy_(a)
        layer.bias.copy_(b)
    return net, dict(history=[[meta["validation"], clock() - start]], choice=meta["indices"][0])


def fit(split, seed, arm):
    (x, y), (v, z), _ = split
    start = clock()
    net = SquareActivity(arm)
    net.normalize(x)
    opt = torch.optim.AdamW(net.parameters(), lr=0.004, weight_decay=0.01)
    g = torch.Generator().manual_seed(seed + 333)
    history = []
    best = -1
    for epoch in range(1, EPOCHS + 1):
        net.train()
        for idx in torch.randperm(len(x), generator=g).split(BATCH):
            opt.zero_grad(set_to_none=True)
            F.nll_loss(net(x[idx]), y[idx]).backward()
            opt.step()
        # Select a real deployable model, including folding into FP32.
        actual = deepcopy(net).eval().fold()
        correct = int((output(actual, v).argmax(1) == z).sum())
        if correct > best:
            best = correct
            chosen = epoch
            deployed = actual
        history.append([correct, clock() - start])
    return deployed, dict(history=history, choice=chosen)


def trial(data, index, seed, arm, write):
    torch.manual_seed(seed)
    test, labels = data[2]
    model, stats = direct(data, arm) if write else fit(data, seed, arm)
    stream = payload(model)
    actual = restore(stream, arm)
    assert payload(actual) == stream
    start = clock()
    scores = output(actual, test)
    seconds = clock() - start
    results = info(scores, labels)
    if write:
        old = json.loads(Path(f"roll_size_{index}.json").read_text())["runs"][arm]["square"]
        assert old["guesses"] == results["guesses"]
        assert old["validation"] == stats["history"][0][0]
    if index == 10 and seed == 11:
        stats["packet"] = base64.b64encode(stream).decode()
    key = ("write_" if write else "bp_") + arm
    print(index, seed, key, results["right"], stats["history"][-1][1], flush=True)
    return dict(
        key=key, seed=seed, sha=sha256(stream).hexdigest(), query=seconds, **results, **stats
    )


def evaluate(corpus, k):
    split = load()[:3] if k == 10 else division(corpus, k)[0]
    jobs = []
    for i, seed in enumerate(SEEDS if k == 10 else (SEEDS[k % 5],)):
        arms = list(ARMS)
        random.Random(seed + 140).shuffle(arms)
        for arm in arms:
            for write in ((False, True) if (i + k) % 2 == 0 else (True, False)):
                jobs.append(trial(split, k, seed, arm, write))
    return dict(fold=k, sizes=[len(a[0]) for a in split], rows=jobs)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folds", type=int, nargs="+", choices=range(11))
    args = p.parse_args()
    warm()
    corpus = whole()
    for k in args.folds:
        Path(f"roll_paired_{k}.json").write_text(
            json.dumps(evaluate(corpus, k), allow_nan=False) + "\n"
        )
