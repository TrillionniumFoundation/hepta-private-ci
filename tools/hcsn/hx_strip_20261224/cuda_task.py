"""Train matched digits models on the assigned accelerator. No provider APIs or input files."""

import hashlib
import json
import random
import time

import numpy as np
import scipy
import sklearn
import torch
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
from torch import nn
from torch.nn.functional import one_hot, cross_entropy

# BUNDLE
from model import Attention
from balance import Balanced, basis


def sync(device):
    if device == "cuda":
        torch.cuda.synchronize()


def trial(device, seed, mode, x, y, e, z, order):
    torch.manual_seed(seed)
    sync(device)
    base = 0
    if device == "cuda":
        torch.cuda.reset_peak_memory_stats()
        base = torch.cuda.memory_allocated()
    start = time.perf_counter()
    name = mode.removesuffix("_ridge")
    net = (Attention(8) if mode == "attention" else Balanced(8, name, 10)).float().to(device)
    if mode.endswith("_ridge"):
        with torch.no_grad():
            net.eval()
            h = net.encode(x).double()
            s = h.std(0, correction=0).clamp_min(1e-4)
            h = h / s
            mean = h.mean(0)
            h = h - mean
            u = one_hot(y, 10).double()
            I = torch.eye(h.shape[1], dtype=h.dtype, device=device)
            W = torch.linalg.solve(h.T @ h + len(x) * 0.02 * I, h.T @ (u - u.mean(0)))
            net.head.weight.copy_((W / s[:, None]).T)
            net.head.bias.copy_(u.mean(0) - mean @ W)
        grad = None
    else:
        opt = torch.optim.AdamW(net.parameters(), lr=0.004, weight_decay=0.01)
        for group in order:
            for ids in group:
                opt.zero_grad(set_to_none=True)
                cross_entropy(net(x[ids]), y[ids]).backward()
                opt.step()
        grad = next(net.parameters()).grad.norm()
    sync(device)
    train = time.perf_counter() - start
    start = time.perf_counter()
    with torch.no_grad():
        score = net.eval()(e)
        pred = score.argmax(1)
        correct = (pred == z).sum()
    sync(device)
    query = time.perf_counter() - start
    if score.device.type != device or not torch.isfinite(score).all():
        raise ArithmeticError("invalid device/output")
    if grad is not None and not (0 < float(grad) < 1e10):
        raise ArithmeticError("backward")
    peak = torch.cuda.max_memory_allocated() - base if device == "cuda" else None
    return dict(
        mode=mode,
        seed=seed,
        train=round(train, 6),
        query=round(query, 6),
        peak=peak,
        n_parameters=sum(p.numel() for p in net.parameters()),
        grad=None if grad is None else float(grad),
        correct=int(correct),
        device=score.device.type,
        pred=hashlib.sha256(pred.cpu().numpy().astype("u1").tobytes()).hexdigest(),
    )


def suite(test=False):
    device = "cpu" if test else "cuda"
    torch.set_num_threads(1)
    if not test and not torch.cuda.is_available():
        raise RuntimeError("no assigned CUDA device")
    if not test:
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
    a, b = load_digits(return_X_y=True)
    key = hashlib.sha256(a.tobytes() + b.tobytes()).hexdigest()
    if key != "f6d9e39f37dc45d327f6db33428ee58970ccceabb2535a5c179de35886b70443":
        raise ValueError("dataset")
    tr, ev = train_test_split(np.arange(len(a)), stratify=b, test_size=0.25, random_state=1224)
    a = a.reshape(-1, 8, 8)
    a = (a - a[tr].mean((0, 1))) / a[tr].std((0, 1)).clip(0.0001)
    x, e = [torch.tensor(a[i], dtype=torch.float32, device=device) for i in (tr, ev)]
    y, z = [torch.tensor(b[i], dtype=torch.long, device=device) for i in (tr, ev)]
    t = time.perf_counter()
    basis("dual")
    basis("fresh")
    warm = nn.Linear(8, 8).to(device)
    warm(x[:10]).sum().backward()
    torch.optim.AdamW(warm.parameters()).step()
    sync(device)
    setup = time.perf_counter() - t
    results = []
    epochs = 1 if test else 18
    seeds = [11] if test else [11, 37, 83, 127, 211]
    for seed in seeds:
        gen = torch.Generator().manual_seed(seed + 333)
        order = [torch.randperm(len(x), generator=gen).to(device).split(256) for _ in range(epochs)]
        modes = [
            "white_dual",
            "dual",
            "white_fresh",
            "lif",
            "attention",
            "tanh",
            "white_dual_ridge",
        ]
        random.Random(seed).shuffle(modes)
        for m in modes:
            results.append(trial(device, seed, m, x, y, e, z, order))
        print("completed", len(results), flush=True)
    info = dict(
        dataset=key,
        train=len(x),
        eval=len(e),
        epochs=epochs,
        steps=epochs * len(order[0]),
        torch=str(torch.__version__),
        numpy=str(np.__version__),
        scipy=str(scipy.__version__),
        sklearn=str(sklearn.__version__),
        accelerator="cpu" if test else torch.cuda.get_device_name(0),
        cuda=torch.version.cuda,
        setup=setup,
        results=results,
    )
    if not test:
        with open("digits.json", "w") as f:
            json.dump(info, f, allow_nan=False)
    return info


if __name__ == "__main__":
    suite()
