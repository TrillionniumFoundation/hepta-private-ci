"""Paired training and fixed-budget Nyström readouts on a larger image task."""

import hashlib
import io
import json
import random
import time
from urllib.request import urlopen

import numpy as np
import torch
from torch import nn
from torch.nn.functional import cross_entropy, one_hot
from sklearn.model_selection import train_test_split

# LOCAL
from adjoint import FastNet, kernel
from adjoint_suite import gaussian
from balance import basis
from model import Attention, Encoder
from cuda_task import sync

# DRIVER
DATA = "731c5ac602752760c8e48fbffcf8c3b850d9dc2a2aedcf2cc48468fc17b673d1"
ARMS = ["fast", "attention", "lif", "tanh", "raw_nys", "fast_nys", "fast_linear"]
SEEDS_LARGE = [11, 37, 83, 127, 211]


def images():
    url = "https://storage.googleapis.com/tensorflow/tf-keras-datasets/mnist.npz"
    with urlopen(url, timeout=70) as f:
        raw = f.read(12000000)
    if hashlib.sha256(raw).hexdigest() != DATA:
        raise ValueError("dataset")
    with np.load(io.BytesIO(raw), allow_pickle=False) as a:
        j, k = train_test_split(
            np.arange(60000), test_size=5000, stratify=a["y_train"], random_state=1224
        )
        return (
            a["x_train"][j],
            a["y_train"][j],
            a["x_train"][k],
            a["y_train"][k],
            a["x_test"],
            a["y_test"],
        )


class PairedAttention(Attention):
    def __init__(self):
        nn.Module.__init__(self)
        self.embed = nn.Linear(98, 14)
        self.pos = nn.Parameter(torch.randn(1, 8, 14) * 0.1)
        self.head = nn.Linear(8 * 14, 10)
        # Set two heads so that the embedding dimension is divisible by their count.
        self.block = nn.TransformerEncoderLayer(
            14, 2, dim_feedforward=42, dropout=0.0, activation="gelu", batch_first=True
        )


def make_net(name):
    if name.startswith("fast"):
        return FastNet(98)
    if name == "attention":
        return PairedAttention()
    if name == "raw_nys":
        return nn.Identity()
    return Encoder(98, mode=name)


@torch.no_grad()
def direct(model, name, x, y, centers):
    raw = name == "raw_nys"

    def encode(x):
        if raw:
            return x.flatten(1).double()
        return torch.cat([model.encode(a) for a in x.split(2048)]).double()

    u = encode(x)
    mean = u.mean(0)
    u = u - mean
    Y = one_hot(y, 10).double()
    mu = Y.mean(0)
    Y = Y - mu
    if name == "fast_linear":
        std = u.std(0, correction=0).clamp_min(1e-4)
        q = u / std
        M = q.T @ q
        M.diagonal().add_(0.02 * len(y))
        A = torch.cholesky_solve(q.T @ Y, torch.linalg.cholesky(M))
        model.head.weight.copy_((A / std[:, None]).T)
        model.head.bias.copy_(mu - mean / std @ A)
        return model, 0
    scale = u.square().sum(1).mean().sqrt()
    u = u / scale
    C = u[centers]
    M = gaussian(C, C)
    M.diagonal().add_(1e-4)
    M.mul_(0.1)
    R = C.new_zeros(len(C), 10)
    for a, b in zip(u.split(4096), Y.split(4096), strict=True):
        k = gaussian(a, C)
        M.addmm_(k.T, k)
        R.addmm_(k.T, b)
    A = torch.cholesky_solve(R, torch.linalg.cholesky(M))
    norm = float((M @ A - R).norm() / R.norm())
    if not norm < 1e-7:
        raise ArithmeticError(norm)

    def score(z):
        return gaussian((encode(z) - mean) / scale, C) @ A + mu

    return score, norm


def evaluate(fn, x, y):
    with torch.no_grad():
        logits = torch.cat([fn(z) for z in x.split(2048)])
        if not logits.isfinite().all():
            raise ArithmeticError("nonfinite scores")
        pred = logits.argmax(1)
        return int((pred == y).sum()), pred


def study(device, mode, seed, X, order, centers):
    x, y, v, u, e, z = X
    torch.manual_seed(seed)
    sync(device)
    base = 0
    if device == "cuda":
        torch.cuda.reset_peak_memory_stats()
        base = torch.cuda.memory_allocated()
    start = time.perf_counter()
    model = make_net(mode).float().to(device)
    params = sum(p.numel() for p in model.parameters())
    path = []
    shots = {}
    linear = mode.endswith(("_nys", "_linear"))
    err = None
    if linear:
        fn, err = direct(model.eval(), mode, x, y, centers)
        val, _ = evaluate(fn, v, u)
        sync(device)
        path.append([val, round(time.perf_counter() - start, 6)])
    else:
        fn = model
        opt = torch.optim.AdamW(model.parameters(), lr=0.004, weight_decay=0.01)
        for i, groups in enumerate(order):
            model.train()
            for j in groups:
                opt.zero_grad(set_to_none=True)
                loss = cross_entropy(model(x[j]), y[j])
                loss.backward()
                opt.step()
            val, _ = evaluate(model.eval(), v, u)
            for level in (95, 97):
                if 100 * val >= level * len(u) and level not in shots:
                    shots[level] = [i + 1, [p.detach().clone() for p in model.parameters()]]
            sync(device)
            path.append([val, round(time.perf_counter() - start, 6)])
    sync(device)
    start = time.perf_counter()
    correct, pred = evaluate(fn, e, z)
    sync(device)
    query = round(time.perf_counter() - start, 6)
    peak = torch.cuda.max_memory_allocated() - base if device == "cuda" else None
    marks = {}
    for level in (95, 97):
        if linear:
            if 100 * val >= level * len(u):
                marks[level] = [1, correct]
        elif level in shots:
            epoch, weights = shots[level]
            with torch.no_grad():
                for p, a in zip(model.parameters(), weights, strict=True):
                    p.copy_(a)
            marks[level] = [epoch, evaluate(model, e, z)[0]]
    return dict(
        mode=mode,
        seed=seed,
        device=pred.device.type,
        parameters=params,
        query=query,
        peak=peak,
        residual=err,
        history=path,
        correct=correct,
        marks=marks,
        pred=hashlib.sha256(pred.cpu().numpy().astype("u1").tobytes()).hexdigest(),
    )


def experiment(smoke=False):
    device = "cpu" if smoke else "cuda"
    torch.set_num_threads(1)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    if smoke:
        rng = np.random.default_rng(12)
        data = [
            arr
            for n in [1000, 250, 250]
            for arr in (rng.integers(0, 256, (n, 28, 28)), rng.integers(0, 10, n))
        ]
    else:
        data = images()
    values = [
        torch.as_tensor(a, device=device, dtype=torch.long if i % 2 else torch.float32)
        for i, a in enumerate(data)
    ]
    sd, mean = torch.std_mean(values[0], correction=0)
    for i in (0, 2, 4):
        values[i] = ((values[i] - mean) / sd).reshape(-1, 8, 98)
    x = values[0]
    n = len(x)
    sync(device)
    t = time.perf_counter()
    warm = nn.Linear(98, 10).to(device)
    warm(x[:32]).sum().backward()
    torch.optim.AdamW(warm.parameters()).step()
    sync(device)
    optim = time.perf_counter() - t
    t = time.perf_counter()
    basis("dual")
    sync(device)
    table = time.perf_counter() - t
    t = time.perf_counter()
    kernel(x.device, x.dtype)
    sync(device)
    compilation = time.perf_counter() - t
    results = []
    for s in SEEDS_LARGE[: 1 if smoke else 5]:
        g = torch.Generator().manual_seed(s + 333)
        order = [
            torch.randperm(n, generator=g).to(device).split(512) for _ in range(1 if smoke else 12)
        ]
        idx = torch.randperm(n, generator=torch.Generator().manual_seed(s + 71))[
            : 128 if smoke else 2048
        ].to(device)
        modes = ARMS.copy()
        random.Random(s).shuffle(modes)
        for name in modes:
            r = study(device, name, s, values, order, idx)
            results.append(r)
            print(s, name, r["correct"], r["history"][-1], flush=True)
    return dict(
        dataset="smoke" if smoke else DATA,
        n=n,
        v=len(values[2]),
        test=len(values[4]),
        device="cpu" if smoke else torch.cuda.get_device_name(0),
        torch=str(torch.__version__),
        cuda=torch.version.cuda,
        optimizer=optim,
        fields=table,
        compile=compilation,
        results=results,
    )


if __name__ == "__main__":
    with open("mnist.json", "w") as f:
        json.dump(experiment(), f, allow_nan=False, separators=(",", ":"))
