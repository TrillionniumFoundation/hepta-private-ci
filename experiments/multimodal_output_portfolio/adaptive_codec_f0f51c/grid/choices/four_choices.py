"""Independent stochastic delivery, simultaneous quality floors. No user data."""

import json
import math
import statistics
import time
from pathlib import Path

import torch


def ordered(q, logits):
    # Interleave candidates by quality. Ties go to the earliest output channel.
    _b, channels, width = q.shape
    ranked, order = q.flatten(1).sort(stable=True)
    mass = logits.softmax(-1) * torch.exp(-0.5 * q)
    weights = mass.flatten(1).gather(1, order)
    code = torch.arange(channels, device=q.device)
    own = (order // width).unsqueeze(2) == code
    deposited = weights.unsqueeze(2) * own
    remaining = deposited.flip(1).cumsum(1).flip(1)
    others = torch.where(own, 1.0, remaining).prod(-1)
    return (weights * others * torch.exp(-2 * ranked)).sum(1)


def dense(q, logits):
    b, channels, width = q.shape
    mass = logits.softmax(-1) * torch.exp(-0.5 * q)
    low = q[:, 0]
    p = mass[:, 0]
    for i in range(1, channels):
        item = q[:, i].reshape((b,) + (1,) * i + (width,))
        current = low.unsqueeze(-1)
        low = torch.where(current <= item, current, item)
        p = p.unsqueeze(-1) * mass[:, i].reshape((b,) + (1,) * i + (width,))
    return (p * torch.exp(-2 * low)).flatten(1).sum(1)


def pass1(fn, q, l, w):
    y = fn(q, l)
    a, b = torch.autograd.grad((w * y).sum(), (q, l))
    return y, a, b


def trial(device, n, width, bits, seed, ties, loops):
    dtype = torch.float64 if bits == 64 else torch.float32
    g = torch.Generator().manual_seed(seed)
    q = torch.rand((n, 4, width), generator=g, dtype=dtype)
    if ties:
        q = q.mul(10).floor() / 10
    l = torch.randn(q.shape, generator=g, dtype=dtype) * 2.5
    w = torch.randn((n,), generator=g, dtype=dtype)
    q, l, w = (t.to(device) for t in (q, l, w))
    q.requires_grad_()
    l.requires_grad_()
    timing = {}
    answers = []
    gpu = device.type == "cuda"
    for fn in (dense, ordered):
        a = pass1(fn, q, l, w)
        answers.append([t.detach().cpu() for t in a])
        del a
        if gpu:
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()
            base = torch.cuda.memory_allocated()
        runs = []
        for _ in range(loops):
            t = time.perf_counter()
            pass1(fn, q, l, w)
            if gpu:
                torch.cuda.synchronize()
            runs.append(1000 * (time.perf_counter() - t))
        timing[fn.__name__] = {
            "ms": statistics.median(runs),
            "extra_bytes": int(torch.cuda.max_memory_allocated() - base)
            if gpu
            else None,
        }
    err = [float((x - y).abs().max()) for x, y in zip(*answers, strict=True)]
    if not all(math.isfinite(x) and x < (2e-12 if bits == 64 else 2e-5) for x in err):
        raise ArithmeticError(err)
    return {
        "batch": n,
        "options": width,
        "bits": bits,
        "seed": seed,
        "ties": ties,
        "loops": loops,
        "abs": err,
        "cost": timing,
    }


def run(gpu=True):
    if gpu:
        if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name():
            raise RuntimeError("requires T4")
        hw = torch.cuda.get_device_name()
        dev = torch.device("cuda")
        cases = [(512, 4, 64), (512, 8, 64), (256, 16, 64), (512, 16, 32), (64, 32, 32)]
    else:
        torch.set_num_threads(1)
        hw = "CPU"
        dev = torch.device("cpu")
        cases = [(128, 4, 64), (128, 8, 64), (16, 16, 64), (16, 16, 32), (1, 32, 32)]
    return {
        "hardware": hw,
        "torch": torch.__version__,
        "results": [
            trial(dev, b, w, f, 58104 + i, tie, 9 if gpu else 5)
            for i, (b, w, f) in enumerate(cases)
            for tie in (False, True)
        ],
    }


if __name__ == "__main__":
    with Path("result.json").open("x") as f:
        print(json.dumps(run(), sort_keys=True), file=f)
