"""Generate CPU/CUDA training replays with the same splits, models and optimizer."""

import argparse
from pathlib import Path
import json
import time

import torch
from torch.nn.functional import one_hot

from adjoint import FastNet, CPP
from bundle import build
from cuda_task import sync


# SHARED
def gaussian(a, b):
    dist = (a * a).sum(1, keepdim=True) + (b * b).sum(1) - 2 * (a @ b.T)
    return torch.exp(-0.5 * dist.clamp_min(0))


@torch.no_grad()
def write_rbf(device, seed, mode, x, y, e, z):
    torch.manual_seed(seed)
    sync(device)
    base = 0
    if device == "cuda":
        torch.cuda.reset_peak_memory_stats()
        base = torch.cuda.memory_allocated()
    start = time.perf_counter()
    net = FastNet().float().to(device).eval() if mode == "fast_kernel" else None

    def features(u):
        return (net.encode(u) if net is not None else u.flatten(1)).double()

    h = features(x)
    mean = h.mean(0)
    scale = (h - mean).square().sum(1).mean().sqrt()
    centers = (h - mean) / scale
    matrix = gaussian(centers, centers)
    matrix.diagonal().add_(0.1)
    alpha = torch.cholesky_solve(one_hot(y, 10).double() - 0.1, torch.linalg.cholesky(matrix))
    sync(device)
    elapsed = time.perf_counter() - start
    start = time.perf_counter()
    score = gaussian((features(e) - mean) / scale, centers) @ alpha
    pred = score.argmax(1)
    correct = (pred == z).sum()
    sync(device)
    query = time.perf_counter() - start
    if score.device.type != device or not score.isfinite().all():
        raise ArithmeticError("invalid kernel prediction")
    peak = torch.cuda.max_memory_allocated() - base if device == "cuda" else None
    return dict(
        mode=mode,
        seed=seed,
        train=round(elapsed, 6),
        query=round(query, 6),
        peak=peak,
        coefficients=alpha.numel(),
        center_bytes=8 * centers.numel(),
        grad=None,
        correct=int(correct),
        device=score.device.type,
        pred=hashlib.sha256(pred.cpu().numpy().astype("u1").tobytes()).hexdigest(),
    )


def warm_kernel(device):
    x = torch.zeros(1, 8, 1, device=device)
    start = time.perf_counter()
    kernel(x.device, x.dtype)
    sync(device)
    cost = time.perf_counter() - start
    checks = verification(device, torch.float32)
    sync(device)
    return cost, checks


# GENERATE
HERE = Path(__file__).resolve().parent


def source():
    a = (HERE / "adjoint.py").read_text().split('if __name__ == "__main__":')[0]
    a = a.split("# BUNDLE")[0] + "CPP = " + repr(CPP) + "\nPTR = " + a.split("PTR = ", 1)[1]
    shared = Path(__file__).read_text().split("# SHARED\n")[1].split("# GENERATE\n")[0]
    orig = build()
    code = (
        orig[: orig.index("def trial(")]
        + a
        + "\n"
        + shared
        + "\n"
        + orig[orig.index("def trial(") :]
    )
    first = code.index("        modes = [")
    last = code.index("        random.Random(seed)", first)
    code = (
        code[:first]
        + '        modes = ["white_dual","fast","fast_ridge","fast_kernel","raw_kernel","lif","attention"]\n'
        + code[last:]
    )
    replacements = [
        (
            '    name = mode.removesuffix("_ridge")',
            '    if mode.endswith("_kernel"):\n        return write_rbf(device,seed,mode,x,y,e,z)\n    name = mode.removesuffix("_ridge")',
        ),
        ("else Balanced(8, name, 10)", 'else FastNet() if name=="fast" else Balanced(8, name, 10)'),
        ("    results = []", "    compile_time, checks = warm_kernel(device)\n    results = []"),
        ("    epochs = 1 if test else 18", "    epochs = 1 if test == 'smoke' else 18"),
        ("[11] if test else", "[11] if test == 'smoke' else"),
        ("        setup=setup,", "        setup=setup, compilation=compile_time, checks=checks,"),
        ('with open("digits.json",', 'with open("fused.json",'),
    ]
    for before, after in replacements:
        if code.count(before) != 1:
            raise ValueError(before)
        code = code.replace(before, after)
    compile(code, "task.py", "exec")
    return code


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("file", type=Path)
    args = p.parse_args()
    args.file.write_text(source())
