"""Common subexpressions for all four information states and both questions."""

import json
import statistics
import time
from pathlib import Path

import torch
from torch import nn
from torch.nn import functional as F


def ids(n, dev):
    k = torch.arange(8 * n, device=dev)
    return k // 8, (k // 4) % 2, k % 4


def merge(model, a, v, q, s):
    z = torch.cat((a, v, F.one_hot(q, 2).to(a), F.one_hot(s, 4).to(a)), 1)
    return -0.45 + 0.4 * model.merge(z).sigmoid()


def expanded(model, x, y):
    i, q, s = ids(len(x), x.device)
    a = x[i]
    v = y[i]
    a = torch.cat(
        (a[:, :40], torch.where(((s & 1) != 0)[:, None, None], a[:, 40:], 0.0)), 1
    )
    v = torch.cat(
        (v[:, :20], torch.where(((s & 2) != 0)[:, None, None], v[:, 20:], 0.0)), 1
    )
    return merge(model, model.voice(a), model.vision(v), q, s)


def pair(stream, x, at):
    root = torch.cat((x[:, :at], torch.zeros_like(x[:, at:])), 1)
    return stream(torch.cat((root, x), 0)).chunk(2)


def shared(model, x, y):
    if x.shape != (len(x), 70, 64) or y.shape != (len(x), 35, 128):
        raise ValueError("paired rows")
    a, b = pair(model.voice, x, 40)
    v, w = pair(model.vision, y, 20)
    voice = torch.stack([a, b, a, b] * 2, 1).flatten(0, 1)
    video = torch.stack([v, v, w, w] * 2, 1).flatten(0, 1)
    _, q, s = ids(len(x), x.device)
    return merge(model, voice, video, q, s)


def block(i, o):
    return nn.Sequential(nn.Linear(i, o), nn.LayerNorm(o), nn.SiLU())


class History(nn.Module):
    def __init__(self, size):
        super().__init__()
        self.first = block(size, 32)
        self.lag = block(160, 48)
        self.pool = block(336, 64)

    def forward(self, x):
        f = self.first(x)
        z = F.pad(f, (0, 0, 2, 2)).unfold(1, 5, len(f[0]) // 35).flatten(2)
        y = self.lag(z).reshape(len(x), 7, 5, 48)
        return self.pool(y.amax(2).flatten(1))


class Initial(nn.Module):
    def __init__(self):
        super().__init__()
        self.voice = History(64)
        self.vision = History(128)
        self.merge = nn.Sequential(*block(134, 96), nn.Linear(96, 8))


def trial(n, dtype, seed, dev, repeats):
    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(seed)
        net = Initial().to(device=dev, dtype=dtype)
        x, y, z = [
            torch.randn(shape, dtype=dtype).to(dev)
            for shape in ((n, 70, 64), (n, 35, 128), (8 * n, 8))
        ]
    x.requires_grad_()
    y.requires_grad_()
    params = (x, y, *net.parameters())
    gpu = dev.type == "cuda"

    def one(fn):
        b = fn(net, x, y)
        return (b, *torch.autograd.grad((b * z).sum() / n, params))

    def barrier():
        if gpu:
            torch.cuda.synchronize()

    samples = {}
    ref = None
    err = []
    for fn in (expanded, shared):
        out = [u.detach().cpu() for u in one(fn)]
        if ref is None:
            ref = out
        else:
            err = [float((a - b).abs().max()) for a, b in zip(ref, out, strict=True)]
        barrier()
        if gpu:
            torch.cuda.reset_peak_memory_stats()
            base = torch.cuda.memory_allocated()
        elapsed = []
        for _ in range(repeats):
            t = time.perf_counter()
            one(fn)
            barrier()
            elapsed.append(1000 * (time.perf_counter() - t))
        samples[fn.__name__] = {
            "median_ms": statistics.median(elapsed),
            "bytes": int(torch.cuda.max_memory_allocated() - base) if gpu else None,
        }
    bound = 1e-11 if dtype == torch.float64 else 5e-5
    if not all(0 <= v < bound for v in err):
        raise ArithmeticError(err)
    return {
        "pairs": n,
        "dtype": str(dtype),
        "seed": seed,
        "outer": repeats,
        "max_error": [err[0], err[1], err[2], max(err[3:])],
        "timing": samples,
    }


def run(gpu=True):
    if gpu:
        if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name():
            raise RuntimeError("T4")
        dev = torch.device("cuda")
        name = torch.cuda.get_device_name()
        sizes = (32, 128, 512)
    else:
        torch.set_num_threads(1)
        dev = torch.device("cpu")
        name = "CPU"
        sizes = (4, 16, 32)
    return {
        "device": name,
        "torch": torch.__version__,
        "cases": [
            trial(n, dtype, 7357 + n, dev, 9 if gpu else 5)
            for dtype in (torch.float64, torch.float32)
            for n in sizes
        ],
    }


if __name__ == "__main__":
    with Path("result.json").open("x") as f:
        print(json.dumps(run(), sort_keys=True, allow_nan=False), file=f)
