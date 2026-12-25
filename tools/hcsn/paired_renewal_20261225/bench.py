"""Locked HAR experiment. No validation/test targets take part in a solve."""

import copy
import json
import random
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

from paired import PairedEncoder
from sensors import data, ARCHIVE
from write import label_body, normalized_solve, set_weights

SEEDS = [113, 227, 349, 461, 577]
ARMS = [
    "hx_bp",
    "hx_write",
    "frozen",
    "flat_write",
    "sigmoid_write",
    "flat_bp",
    "sigmoid_bp",
    "lif",
    "attention",
    "linear",
]
PENALTIES = [0.0001, 0.001, 0.01, 0.1]


class LIF(nn.Module):
    def __init__(self):
        super().__init__()
        self.a, self.b, self.head = (
            nn.Linear(12, 34),
            nn.Linear(34, 34),
            nn.Linear(34, 6),
        )

    @staticmethod
    def fire(x):
        potential, spikes = 0.0, []
        for u in x.unbind(1):
            potential = 0.75 * potential + u
            s = torch.sigmoid(5 * (potential - 0.5))
            hard = (potential >= 0.5).to(x)
            spike = hard + (s - s.detach())
            potential = potential - 0.5 * spike
            spikes.append(spike)
        return torch.stack(spikes, 1)

    def forward(self, x):
        return self.head(self.fire(self.b(self.fire(self.a(x)))).mean(1))


class Attention(nn.Module):
    def __init__(self):
        super().__init__()
        self.embed = nn.Linear(12, 12)
        self.pos = nn.Parameter(0.02 * torch.randn(8, 12))
        self.block = nn.TransformerEncoderLayer(
            12, 3, 30, dropout=0.0, batch_first=True, activation="gelu"
        )
        self.head = nn.Linear(12, 6)

    def forward(self, x):
        return self.head(self.block(self.embed(x) + self.pos).mean(1))


class Linear(nn.Module):
    def __init__(self):
        super().__init__()
        self.head = nn.Linear(12, 6)

    def forward(self, x):
        return self.head(x.mean(1))


def build(arm, seed, dev):
    torch.manual_seed(seed)
    options = {"lif": LIF, "attention": Attention, "linear": Linear}
    if arm in options:
        return options[arm]().to(dev)
    mode = "hx" if arm == "frozen" else arm.split("_")[0]
    return PairedEncoder(mode=mode).to(dev)


def sync(dev):
    if dev.type == "cuda":
        torch.cuda.synchronize(dev)
    return time.perf_counter()


def fit(net, arm, train, val, seed, epochs=16):
    x, y = train
    dev = x.device
    history, best, check = [], -1.0, None
    start = sync(dev)

    @torch.no_grad()
    def score():
        nonlocal best, check
        net.eval()
        acc = (net(val[0]).argmax(-1) == val[1]).float().mean().item()
        if acc > best:
            best = acc
            check = copy.deepcopy(net.state_dict())
        history.append([acc, sync(dev) - start])

    if arm.endswith("_bp") or arm in ("lif", "attention"):
        opt = torch.optim.AdamW(net.parameters(), lr=0.006, weight_decay=0.01)
        rng = torch.Generator(device=dev).manual_seed(seed + 2)
        for epoch in range(epochs):
            net.train()
            for idx in torch.randperm(len(x), device=dev, generator=rng).split(256):
                opt.zero_grad(set_to_none=True)
                loss = F.cross_entropy(net(x[idx]), y[idx])
                loss.backward()
                opt.step()
            if not torch.isfinite(loss):
                raise ArithmeticError(arm)
            score()
    else:
        with torch.no_grad():
            target = F.one_hot(y, 6).to(x)
            if arm == "linear":
                features = x.mean(1)
            elif arm == "frozen":
                features = net.stream(x)[0].mean(1)
            else:
                features = label_body(net, x, y, seed)
            for penalty in PENALTIES:
                set_weights(net.head, normalized_solve(features, target, penalty))
                score()
    net.load_state_dict(check)
    seconds = sync(dev) - start
    if not all(torch.isfinite(p).all() for p in net.parameters()):
        raise ArithmeticError("nonfinite checkpoint")
    return dict(
        arm=arm,
        seed=seed,
        history=history,
        seconds=seconds,
        best_index=int(np.argmax([r[0] for r in history])),
        validation=best,
        parameters=sum(p.numel() for p in net.parameters()),
    )


@torch.no_grad()
def assess(net, test, subjects):
    x, y = test
    pred = net(x)
    if not torch.isfinite(pred).all():
        raise ArithmeticError("nonfinite predictions")
    correct = (pred.argmax(-1) == y).cpu().numpy()
    result = dict(
        test=float(correct.mean()),
        subjects={
            str(i): [int(correct[subjects == i].sum()), int((subjects == i).sum())]
            for i in np.unique(subjects)
        },
        correct=np.packbits(correct).tobytes().hex(),
    )
    for name, idx in [
        ("acc_only", [3, 4, 5, 9, 10, 11]),
        ("gyro_only", [0, 1, 2, 6, 7, 8]),
    ]:
        masked = x.clone()
        masked[:, :, idx] = 0
        result[name] = (net(masked).argmax(-1) == y).float().mean().item()
    return result


def run(device, path, raw=None, seeds=SEEDS, arms=ARMS, epochs=16, dataset=data):
    torch.set_num_threads(1)
    dev = torch.device(device)
    name = torch.cuda.get_device_name(dev) if dev.type == "cuda" else "CPU"
    if dev.type == "cuda" and "T4" not in name:
        raise RuntimeError("T4 required")
    probe = torch.arange(12.0, device=dev).reshape(3, 4)
    proof = float((probe @ probe.T).trace().item())
    if proof != 506.0:
        raise ArithmeticError("device probe")
    t0 = sync(dev)
    train, val, test, groups = dataset(dev, raw)
    result = dict(
        device=name,
        torch=torch.__version__,
        probe=proof,
        seed_order=seeds,
        archive=ARCHIVE,
        sizes=[len(a[0]) for a in (train, val, test)],
        preparation=sync(dev) - t0,
        records=[],
    )
    t0 = sync(dev)
    for arm in arms:
        fit(
            build(arm, 53, dev),
            arm,
            tuple(z[:256] for z in train),
            tuple(z[:128] for z in val),
            53,
            1,
        )
    result["warmup"] = sync(dev) - t0
    for seed in seeds:
        order = list(arms)
        random.Random(seed + 6).shuffle(order)
        for arm in order:
            net = build(arm, seed, dev)
            if dev.type == "cuda":
                torch.cuda.reset_peak_memory_stats()
            rec = fit(net, arm, train, val, seed, epochs)
            if dev.type == "cuda":
                rec["allocated_peak"] = torch.cuda.max_memory_allocated()
            rec.update(assess(net, test, groups))
            result["records"].append(rec)
            print(arm, seed, rec["seconds"], rec["validation"], rec["test"], flush=True)
            Path(path).write_text(
                json.dumps(result, allow_nan=False, separators=(",", ":")) + "\n"
            )
    return result


if __name__ == "__main__":
    import sys

    run("cpu", sys.argv[2], Path(sys.argv[1]).read_bytes())
