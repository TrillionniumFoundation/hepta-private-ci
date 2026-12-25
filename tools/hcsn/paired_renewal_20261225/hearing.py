"""Direct time-contrast projection writes and BP on the identical paired SHD model."""

import copy
import hashlib
import json
from pathlib import Path
import random
import sys
import time

import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

from bench import LIF, SEEDS
from paired import CURVE, kernel, propagate, speed
from trajectory import calibrate
from write import set_weights

ARMS = [
    "pair",
    "flat",
    "logistic",
    "speed",
    "restart",
    "cosine",
    "linear",
    "bp",
    "lif",
    "attention",
]
BP = ["bp", "lif", "attention"]
TABLE = torch.tensor(CURVE["pieces"], dtype=torch.float32)
CENTER, SLOPE = calibrate()
CLOCK = time.perf_counter


def panel(path):
    manifest = "clock.json" if Path(path).name == "mass.npz" else "spikes.json"
    info = json.loads(Path(__file__).with_name(manifest).read_text())
    with np.load(path, allow_pickle=False) as archive:
        d = dict(archive)
    for part in ("train", "test"):
        for key, count in (("x", "count"), ("y", "labels"), ("speaker", "speaker")):
            if (
                hashlib.sha256(d[part + "_" + key].tobytes()).hexdigest()
                != info[part][count + "_sha256"]
            ):
                raise ValueError("event cache digest")
    fit = torch.from_numpy(d["train_speaker"] != 11)
    speakers = torch.from_numpy(d["test_speaker"])
    if {4, 5} & set(d["train_speaker"]) or int(
        (speakers.eq(4) | speakers.eq(5)).sum()
    ) != 1840:
        raise ValueError("speaker partition")
    x, t = [torch.from_numpy(d[k + "_x"]).float().sqrt() for k in ("train", "test")]
    y, v = [torch.from_numpy(d[k + "_y"]) for k in ("train", "test")]
    mu = x[fit].mean((0, 1))
    sd = x[fit].std((0, 1), correction=0).clamp_min(1.0e-4)
    x, t = (x - mu) / sd, (t - mu) / sd
    permutation = torch.rand(
        len(t), 16, generator=torch.Generator().manual_seed(905)
    ).argsort(1)
    return (
        (x[fit], y[fit]),
        (x[~fit], y[~fit]),
        (t, v),
        speakers,
        t[torch.arange(len(t))[:, None], permutation],
    )


class Hear(nn.Module):
    def __init__(self, arm, seed):
        super().__init__()
        torch.manual_seed(seed)
        self.arm = arm
        if arm == "attention":
            self.proj = nn.Linear(70, 48)
            self.pos = nn.Parameter(0.05 * torch.randn(16, 48))
            self.block = nn.TransformerEncoderLayer(
                48,
                4,
                24,
                dropout=0.0,
                activation="gelu",
                batch_first=True,
                norm_first=True,
            )
            dim = 8 * 48
        elif arm == "lif":
            self.proj = nn.Linear(70, 101)
            dim = 8 * 101
        elif arm == "linear":
            dim = 16 * 70
        else:
            self.proj = nn.Linear(70, 60)
            dim = 8 * (60 if arm in ("speed", "flat") else 120)
        self.head = nn.Linear(dim, 20)

    def encode(self, x):
        a = self.arm
        if a == "linear":
            return x.flatten(1)
        z = self.proj(x)
        if a == "lif":
            h = LIF.fire(z)
        elif a == "attention":
            h = self.block(z + self.pos)
        else:
            v = (
                torch.sigmoid(4 * SLOPE * z)
                if a == "logistic"
                else speed(CENTER + z, TABLE)
            )
            if a == "speed":
                h = 2 * v - 1
            elif a == "flat":
                h = kernel(16, v) @ (2 * v - 1)
            elif a == "restart":
                delta = (0.85 / (2 * torch.pi)) * torch.sin(2 * torch.pi * v)
                h = kernel(16, v) @ (2 * torch.cat([v + delta, v - delta], -1) - 1)
            else:
                h = propagate(v)[0]
        return h.unflatten(1, (8, 2)).mean(2).flatten(1)

    def forward(self, x):
        return self.head(self.encode(x))


def all_features(f, x):
    return torch.cat([f(u) for u in x.split(256)])


@torch.no_grad()
def projection(model, x, y):
    mean = x.mean((0, 1))
    d = (x - mean).flatten(0, 1)
    scatter = d.T @ d / len(d) + 0.04 * torch.eye(d.size(1))
    target = F.one_hot(y, 20).to(x)
    means = ((target / target.sum(0)).T @ x.flatten(1)).reshape(20, 16, 70)
    means = means - means.mean(0)
    white = torch.linalg.solve(scatter, means.flatten(0, 1).T).T.reshape_as(means)
    p = torch.einsum("ctd,csd->ts", means, white)
    ev, vec = torch.linalg.eigh((p + p.T) / 2)
    b = vec[:, -3:]
    if model.arm == "cosine":
        t = (torch.arange(16) + 0.5) * (torch.pi / 16.0)
        b = F.normalize((t[:, None] * torch.arange(3)).cos(), dim=0)
    b = b * torch.sign(b[b.abs().argmax(0), torch.arange(3)])
    w = torch.einsum("tk,ctd->dkc", b, white).flatten(1)
    w = w * (0.45 / (d @ w).std(0, correction=0).clamp_min(1.0e-5))
    set_weights(model.proj, torch.cat((w, (-mean @ w)[None])))
    return float((b * (p @ b)).sum() / ev.sum())


@torch.no_grad()
def write(model, train, valid):
    x, y = train
    start = CLOCK()
    fraction = projection(model, x, y) if model.arm != "linear" else None
    z = all_features(model.encode, x)
    zv = all_features(model.encode, valid[0])
    loc = z.mean(0)
    scale = z.std(0, correction=0).clamp_min(0.01)
    z = (z - loc) / scale
    target = F.one_hot(y, 20).to(x)
    avg = target.mean(0)
    gram = z.T @ z / len(z)
    cross = z.T @ (target - avg) / len(z)
    best = -1
    history = []
    for reg in [0.001, 0.01, 0.1, 1.0]:
        w = torch.cholesky_solve(
            cross, torch.linalg.cholesky(gram + reg * torch.eye(len(gram)))
        )
        w = w / scale[:, None]
        params = torch.cat([w, (avg - loc @ w)[None]])
        set_weights(model.head, params)
        n = int((model.head(zv).argmax(1) == valid[1]).sum())
        if n > best:
            best, chosen, penalty = n, params, reg
        history.append([n, CLOCK() - start])
    set_weights(model.head, chosen)
    return dict(
        history=history, ridge=penalty, fraction=fraction, seconds=CLOCK() - start
    )


def train_bp(model, train, valid, seed, epochs):
    x, y = train
    start = CLOCK()
    opt = torch.optim.AdamW(model.parameters(), lr=0.003, weight_decay=0.01)
    rng = torch.Generator().manual_seed(seed + 2)
    best = -1
    history = []
    for _ in range(epochs):
        model.train()
        for idx in torch.randperm(len(x), generator=rng).split(256):
            opt.zero_grad(set_to_none=True)
            loss = F.cross_entropy(model(x[idx]), y[idx])
            loss.backward()
            opt.step()
        with torch.no_grad():
            model.eval()
            n = int((all_features(model, valid[0]).argmax(1) == valid[1]).sum())
            if n > best:
                best, chosen = n, copy.deepcopy(model.state_dict())
            history.append([n, CLOCK() - start])
    model.load_state_dict(chosen)
    return dict(history=history, seconds=CLOCK() - start)


@torch.no_grad()
def evaluate(model, test, who, shuffled):
    model.eval()
    x, y = test

    def hits(t):
        r = all_features(model, t)
        if not torch.isfinite(r).all():
            raise ValueError("nonfinite logits")
        return (r.argmax(1) == y).numpy()

    correct = hits(x)
    altered = hits(shuffled)
    mask = ((who == 4) | (who == 5)).numpy()
    return dict(
        official=int(correct.sum()),
        new=int(correct[mask].sum()),
        four=int(correct[who.numpy() == 4].sum()),
        five=int(correct[who.numpy() == 5].sum()),
        shuffled=int(altered[mask].sum()),
        decisions=np.packbits(correct).tobytes().hex(),
        shuffled_decisions=np.packbits(altered).tobytes().hex(),
    )


def run(path, out):
    torch.set_num_threads(1)
    train, valid, test, who, other = panel(path)
    meta = dict(
        torch=torch.__version__,
        sizes=[len(a[0]) for a in (train, valid, test)],
        four=int((who == 4).sum()),
        five=int((who == 5).sum()),
        speaker4=np.packbits((who == 4).numpy()).tobytes().hex(),
        speaker5=np.packbits((who == 5).numpy()).tobytes().hex(),
        records=[],
    )

    def fit(m, s, small=False):
        t, v = train, valid
        if small:
            t, v = tuple(a[:512] for a in t), tuple(a[:256] for a in v)
        if m.arm in BP:
            return train_bp(m, t, v, s, 1 if small else 12)
        return write(m, t, v)

    for name in ARMS:
        fit(Hear(name, 53), 53, True)
    for seed in SEEDS[:3]:
        names = ARMS.copy()
        random.Random(seed + 13).shuffle(names)
        for a in names:
            model = Hear(a, seed)
            stats = fit(model, seed)
            rec = dict(
                arm=a,
                seed=seed,
                parameters=sum(p.numel() for p in model.parameters()),
                **stats,
                **evaluate(model, test, who, other),
            )
            meta["records"].append(rec)
            print(
                seed,
                a,
                rec["new"],
                rec["official"],
                round(rec["seconds"], 3),
                flush=True,
            )
            Path(out).write_text(
                json.dumps(meta, allow_nan=False, separators=(",", ":")) + "\n"
            )


if __name__ == "__main__":
    run(*sys.argv[1:])
