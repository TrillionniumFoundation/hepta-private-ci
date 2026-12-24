"""Two time scales on paired raw sensor windows with subject-disjoint evaluation."""

import hashlib
import io
import json
import os
from pathlib import Path
import random
import time
from urllib.request import urlopen
import zipfile

import numpy as np
import torch
from torch import nn
from torch.nn.functional import cross_entropy, one_hot

# LOCAL
from quality import sensors
from model import lif
from adjoint import FastNet, kernel
from adjoint_suite import gaussian
from cuda_task import sync

# PYRAMID
TEMP_ARMS = [
    "boundary",
    "shuffle",
    "lif",
    "tanh",
    "diagonal",
    "attention",
    "boundary_kernel",
    "summary_kernel",
]
SEEDS_TIME = [11, 37, 83, 127, 211]


def get_inputs(local):
    if not local:
        url = "https://archive.ics.uci.edu/static/public/240/human+activity+recognition+using+smartphones.zip"
        with urlopen(url, timeout=80) as f:
            payload = f.read(70000000)
        if (
            hashlib.sha256(payload).hexdigest()
            != "c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031"
        ):
            raise ValueError("unexpected UCI HAR archive")
        with zipfile.ZipFile(io.BytesIO(payload)) as outer:
            raw = outer.read("UCI HAR Dataset.zip")
        os.environ["HAR"] = "har_input.zip"
        with open("har_input.zip", "xb") as f:
            f.write(raw)
    x, y, e, z, sha, val = sensors(raw_frames=True)
    with zipfile.ZipFile(Path(os.environ["HAR"])) as f:
        ids = np.fromstring(
            f.read("UCI HAR Dataset/test/subject_test.txt").decode("ascii"), sep=" ", dtype=int
        )
    center = x[~val].mean((0, 1))
    sd = x[~val].std((0, 1), correction=0)
    a, b = (x - center) / sd, (e - center) / sd
    return (a[~val], y[~val], a[val], y[val], b, z), ids, sha


class Twin(nn.Module):
    def __init__(self, mode):
        super().__init__()
        self.mode = mode
        if mode == "attention":
            self.embed = nn.Linear(12, 12)
            self.pos = nn.Parameter(torch.randn(1, 64, 12) * 0.1)
            self.attn = nn.TransformerEncoderLayer(
                12, 3, dim_feedforward=36, dropout=0.0, batch_first=True, activation="gelu"
            )
            self.head = nn.Linear(12, 6)
            return
        self.emb = nn.Linear(12, 24)
        self.zoom = nn.Linear(48, 24)
        self.head = nn.Linear(24 * 8, 6)
        for layer in (self.emb, self.zoom):
            nn.init.normal_(layer.weight, std=0.65 / (layer.in_features**0.5))
            nn.init.zeros_(layer.bias)
        if mode in ["boundary", "shuffle", "boundary_kernel"]:
            self.op = FastNet().float().transport
        if mode == "diagonal":
            self.logit = nn.Parameter(torch.zeros(2, 24))

    def layer(self, x, i):
        if self.mode == "lif":
            return lif(x)
        if self.mode in ["diagonal", "tanh"]:
            a = 0.65 if self.mode == "tanh" else self.logit[i].sigmoid()
            h = torch.zeros_like(x[:, 0])
            values = []
            for u in x.unbind(1):
                h = a * h + (1 - a) * u
                if self.mode == "tanh":
                    h = h.tanh()
                values.append(h.tanh() if self.mode == "diagonal" else h)
            return torch.stack(values, 1)
        return self.op(x)

    def embed_steps(self, x):
        pair = x.reshape(len(x), 64, 12)
        if self.mode == "attention":
            return self.attn(self.embed(pair) + self.pos).mean(1)
        local = self.layer(self.emb(pair).reshape(-1, 8, 24), 0)
        summary = torch.cat([local.mean(1), local.std(1, correction=0)], 1)
        upper = self.layer(self.zoom(summary.reshape(-1, 8, 48)), 1)
        return upper.flatten(1)

    def forward(self, x):
        return self.head(self.embed_steps(x))


@torch.no_grad()
def fixed(model, x, y, idx):
    def features(a):
        if model is None:
            w = a.view(len(a), 8, 16, 6)
            return (
                torch.cat([w.mean(2), torch.log(w.std(2, correction=0) + 1e-5)], 2)
                .flatten(1)
                .double()
            )
        return torch.cat([model.embed_steps(x) for x in a.split(512)]).double()

    a = features(x)
    m = a.mean(0)
    sd = a.std(0, correction=0).clamp_min(1e-4)
    a = (a - m) / sd
    scale = a.square().sum(1).mean().sqrt()
    a = a / scale
    c = a[idx]
    D = gaussian(a, c)
    Y = one_hot(y, 6).double()
    bias = Y.mean(0)
    M = D.T @ D + 0.1 * gaussian(c, c)
    M.diagonal().add_(1e-5)
    A = torch.cholesky_solve(D.T @ (Y - bias), torch.linalg.cholesky(M))

    def predict(e):
        return gaussian((features(e) - m) / sd / scale, c) @ A + bias

    return predict


def case(device, s, mode, arrays, ids, steps, idx, perm):
    x, y, v, u, e, z = arrays
    torch.manual_seed(s)
    sync(device)
    start = time.perf_counter()
    if mode == "shuffle":
        x, v, e = [a[:, perm] for a in (x, v, e)]
    model = None if mode == "summary_kernel" else Twin(mode).to(device)
    params = sum(p.numel() for p in model.parameters()) if model is not None else 0
    if mode.endswith("_kernel"):
        if model is not None:
            model.eval()
        fn = fixed(model, x, y, idx)
    else:
        opt = torch.optim.AdamW(model.parameters(), lr=0.004, weight_decay=0.01)
        for batches in steps:
            for j in batches:
                opt.zero_grad(set_to_none=True)
                cross_entropy(model(x[j]), y[j]).backward()
                opt.step()
        fn = model.eval()
    with torch.no_grad():
        val = torch.cat([fn(a) for a in v.split(512)])
        correct = int((val.argmax(1) == u).sum())
        sync(device)
        fit = time.perf_counter() - start
        start = time.perf_counter()
        score = torch.cat([fn(a) for a in e.split(512)])
        pred = score.argmax(1)
        hit = pred == z
        sync(device)
        query = time.perf_counter() - start
    if not score.isfinite().all() or not val.isfinite().all():
        raise ArithmeticError("score")
    k = hit.cpu().numpy()
    return dict(
        mode=mode,
        seed=s,
        train=round(fit, 6),
        query=round(query, 6),
        params=params,
        val=correct,
        correct=int(k.sum()),
        by_subject=[int(k[ids == p].sum()) for p in np.unique(ids)],
        pred=hashlib.sha256(pred.cpu().numpy().astype("u1").tobytes()).hexdigest(),
    )


def temporal(smoke=False):
    torch.set_num_threads(1)
    device = "cpu" if smoke else "cuda"
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    arrays, ids, sha = get_inputs(smoke)
    parts = [a[: min(400, len(a))].to(device) if smoke else a.to(device) for a in arrays]
    ids = ids[: len(parts[-1])]
    n = len(parts[0])
    t = time.perf_counter()
    tmp = nn.Linear(12, 6).to(device)
    tmp(parts[0][:1].reshape(-1, 12)).sum().backward()
    torch.optim.AdamW(tmp.parameters()).step()
    kernel(parts[0].device, torch.float32)
    Twin("boundary").to(device)
    sync(device)
    setup = time.perf_counter() - t
    records = []
    for s in SEEDS_TIME[: 1 if smoke else 5]:
        g = torch.Generator().manual_seed(s + 333)
        order = [
            torch.randperm(n, generator=g).to(device).split(256) for _ in range(1 if smoke else 18)
        ]
        idx = torch.randperm(n, generator=torch.Generator().manual_seed(s + 71))[
            : 128 if smoke else 1024
        ].to(device)
        perm = torch.randperm(128, generator=torch.Generator().manual_seed(s + 711)).to(device)
        modes = TEMP_ARMS.copy()
        random.Random(s).shuffle(modes)
        for mode in modes:
            r = case(device, s, mode, parts, ids, order, idx, perm)
            records.append(r)
            print(s, mode, r["correct"], flush=True)
    return dict(
        dataset=sha,
        n=n,
        val=len(parts[2]),
        test=len(parts[4]),
        subjects=np.unique(ids).tolist(),
        counts=np.unique(ids, return_counts=True)[1].tolist(),
        setup=setup,
        torch=str(torch.__version__),
        cuda=torch.version.cuda,
        device="cpu" if smoke else torch.cuda.get_device_name(0),
        results=records,
    )


if __name__ == "__main__":
    with open("time.json", "w") as f:
        json.dump(temporal(), f, separators=(",", ":"), allow_nan=False)
