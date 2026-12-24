"""Subject-held-out, raw inertial frames. One CPU thread per replication."""

import argparse
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import random
import time
import zipfile
import numpy as np

import torch
import torch.nn.functional as F
from torch import nn
from quality import sensors, SEEDS
from roll_cell import MODES, evaluate, table, equilibrium
from roll_native import BASIC, binary, native, parameters

ARMS = (*MODES, *BASIC, "tied", "transformer")
EPOCHS = 10
BATCH = 128
RIDGE = (1e-5, 0.0001, 0.001, 0.01, 0.1, 1.0)
TARGET = 0.87


def load():
    x, y, e, z, key, mask = sensors(raw_frames=True)
    mu = x[~mask].mean((0, 1))
    sigma = x[~mask].std((0, 1), correction=0)
    x, e = (x - mu) / sigma, (e - mu) / sigma
    return (x[~mask], y[~mask]), (x[mask], y[mask]), (e, z), key


def subjects(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return np.fromstring(
            z.read("UCI HAR Dataset/test/subject_test.txt").decode(), sep=" ", dtype=int
        )


def pool(x):
    parts = x.unflatten(1, (4, 32))
    mu = parts.mean(2)
    sd = (parts.var(2, correction=0) + 1e-6).sqrt()
    return torch.cat([mu, sd], -1).flatten(1)


class Encoder(nn.Module):
    reduce = staticmethod(pool)

    def __init__(self, arm):
        super().__init__()
        self.arm = arm
        width = 8 if arm == "transformer" else 16
        self.embed = nn.Linear(6, width)
        self.out = nn.Linear(width, width)
        self.head = nn.Linear(width * 8, 6)
        if arm in MODES:
            ctrl = table(arm)
            q, _ = equilibrium(ctrl, arm != "noqueue")
            # Common small-signal feedforward gain. Preserve the sign of each channel.
            self.scale = float(abs(0.085 * (1 - 2 * q) * evaluate(ctrl, np.array(0.2), True)[1]))
        else:
            self.scale = 1.0
        if arm == "transformer":
            self.qkv = nn.Linear(width, width * 3)
            self.ff = nn.Sequential(nn.Linear(width, 24), nn.GELU(), nn.Linear(24, width))
            self.norm1 = nn.LayerNorm(width)
            self.norm2 = nn.LayerNorm(width)
        if arm in ("tied", "transformer"):
            phase = torch.arange(128)[:, None] * torch.exp(
                -np.log(10000) * torch.arange(width // 2) * 2 / width
            )
            self.register_buffer("position", 0.1 * torch.cat([phase.sin(), phase.cos()], -1))

    def features(self, x):
        x = self.embed(x)
        if self.arm == "transformer":
            x = x + self.position
            q, k, v = self.qkv(x).unflatten(-1, (3, 2, 4)).permute(2, 0, 3, 1, 4).unbind()
            a = F.scaled_dot_product_attention(q, k, v, is_causal=True)
            h = self.norm1(x + self.out(a.transpose(1, 2).flatten(2)))
            return self.reduce(self.norm2(h + self.ff(h)))
        if self.arm == "tied":
            x = (x + self.position).unsqueeze(1)
            y = F.scaled_dot_product_attention(x, x, x, is_causal=True).squeeze(1)
            return self.reduce(torch.tanh(self.out(y)))
        x = native(x, mode=self.arm)[0] / self.scale
        return self.reduce(native(self.out(x), mode=self.arm)[0] / self.scale)

    def forward(self, x):
        return self.head(self.features(x))


@torch.no_grad()
def output(net, x, *, features=False):
    return torch.cat([(net.features(b) if features else net(b)) for b in x.split(BATCH)])


def info(logits, y):
    if not logits.isfinite().all():
        raise ArithmeticError("invalid logits")
    pred = logits.argmax(1)
    return {"right": int((pred == y).sum()), "guesses": "".join(map(str, pred.tolist()))}


def subject_key(people, labels):
    return dict(person=[int(v) for v in people], truth="".join(map(str, labels.tolist())))


@torch.no_grad()
def closed(net, train, val, test):
    start = time.process_time()
    f = output(net, train[0], features=True).double()
    v = output(net, val[0], features=True).double()
    labels = F.one_hot(train[1], 6).double()
    m = labels.mean(0)
    mu = f.mean(0)
    scale = f.std(0, correction=0).clamp_min(1e-4)
    x = (f - mu) / scale
    xx = x.T @ x / len(x)
    xy = x.T @ (labels - m) / len(x)
    choices = []
    for r in RIDGE:
        w = torch.linalg.solve(xx + r * torch.eye(xx.shape[0], dtype=xx.dtype), xy) / scale[:, None]
        b = m - mu @ w
        choices.append((int(((v @ w + b).argmax(1) == val[1]).sum()), r, w, b))
    right, r, w, b = max(choices, key=lambda k: k[0])
    # Evaluate the actual FP32 head, including the intercept folded into the write.
    net.head.weight.copy_(w.T)
    net.head.bias.copy_(b)
    valid = int((net.head(v.float()).argmax(1) == val[1]).sum())
    cpu = time.process_time() - start
    return dict(
        cpu=cpu, validation=valid, ridge=r, selection64=right, **info(output(net, test[0]), test[1])
    )


def trial(seed, arm, splits, factory=Encoder):
    train, val, test = splits
    torch.manual_seed(seed)
    net = factory(arm)
    direct = closed(deepcopy(net), train, val, test)
    g = torch.Generator().manual_seed(seed + 333)
    orders = [torch.randperm(len(train[0]), generator=g).split(BATCH) for _ in range(EPOCHS)]
    best = -1
    history = []
    start = time.process_time()
    opt = torch.optim.AdamW(net.parameters(), lr=0.004, weight_decay=0.01)
    for ep, order in enumerate(orders, 1):
        net.train()
        for idx in order:
            opt.zero_grad(set_to_none=True)
            loss = F.cross_entropy(net(train[0][idx]), train[1][idx])
            loss.backward()
            opt.step()
        net.eval()
        with torch.no_grad():
            correct = int((output(net, val[0]).argmax(1) == val[1]).sum())
        if correct > best:
            best = correct
            chosen = ep
            save = deepcopy(net.state_dict())
        history.append([correct, time.process_time() - start])
        print(seed, arm, ep, correct, round(history[-1][1], 3), flush=True)
    net.load_state_dict(save)
    return dict(
        weights=sum(p.numel() for p in net.parameters()),
        scale=net.scale,
        direct=direct,
        history=history,
        chosen=chosen,
        **info(output(net, test[0]), test[1]),
    )


def main():
    import os

    p = argparse.ArgumentParser()
    p.add_argument("seed", type=int, choices=SEEDS)
    p.add_argument("dest", type=Path)
    args = p.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    train, val, test, key = load()
    people = subjects(Path(os.environ["HAR"]).read_bytes())
    assert len(people) == len(test[1]) == 2947
    args.dest.mkdir(exist_ok=True, parents=True)
    y = subject_key(people, test[1])
    packet = dict(
        seed=args.seed,
        source=key,
        sizes=[len(k[0]) for k in (train, val, test)],
        target=TARGET,
        partition=hashlib.sha256(json.dumps(y, sort_keys=True).encode()).hexdigest(),
        arms={},
    )
    if args.seed == SEEDS[0]:
        (args.dest / "roll_subjects.json").write_text(json.dumps(y) + "\n")
    binary()
    for arm in (*MODES, *BASIC):
        parameters(arm)
    warm = Encoder("transformer")
    warm(train[0][:16]).sum().backward()
    torch.optim.AdamW(warm.parameters()).step()
    order = list(ARMS)
    random.Random(args.seed).shuffle(order)
    for arm in order:
        packet["arms"][arm] = trial(args.seed, arm, (train, val, test))
        name = args.dest / f"roll_har_{args.seed}.json"
        name.write_text(json.dumps(packet, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
