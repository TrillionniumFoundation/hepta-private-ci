"""Self-contained synthetic root and value-gradient benchmark, no recordings."""

import json
import math
import statistics
import time
from pathlib import Path

import torch

from soft_dispatch import COUNT, PRICE, Trees


def sample(device, n):
    rng = torch.Generator().manual_seed(57152)
    q = torch.rand((n, 4, COUNT), generator=rng, dtype=torch.float64) * 0.30 - 0.06
    p = torch.rand((n, 4), generator=rng, dtype=torch.float64) + 0.005
    p = p / p.sum(1, keepdim=True)
    d = torch.rand(q.shape, generator=rng, dtype=torch.float64) - 0.5
    return tuple(x.to(device) for x in (q, p, d))


def compare(op, q, p, d, t, f):
    v, jac, prob = op.solve(q, p, t, f)
    test = q.detach().requires_grad_(True)
    a = op.fold(test, p, t, f)
    b = torch.autograd.grad(a.sum(), test)[0]
    error = float((jac - b).abs().max())
    same = float((a.detach() - v).abs().max())
    total = float((prob.sum(2) - 1).abs().max())
    minimum = float(prob.min())
    lower = float((jac / p[:, :, None]).min())
    if not (
        error < 1e-12
        and same < 1e-12
        and total < 1e-12
        and minimum >= f / COUNT - 1e-14
        and lower >= 5 * f / (16 * COUNT) - 1e-14
    ):
        raise ArithmeticError("incorrect mass, floor or derivative")
    h = 1e-6
    fd = (op.fold(q + d * h, p, t, f) - op.fold(q - d * h, p, t, f)) / (2 * h)
    gap = float((fd - (d * jac).sum((1, 2))).abs().max())
    if t > 0 and gap > 2e-8:
        raise ArithmeticError("finite difference")
    hard = op.fold(q, p, 0.0, 0.0)
    bound = 1.16 * ((1 - f) * t * math.log(1056.0) + 0.266 * f)
    loss = float((hard - v).max())
    if float((hard - v).min()) < -1e-13 or loss > bound + 1e-12:
        raise ArithmeticError("value loss")
    return {
        "temperature": t,
        "floor": f,
        "value_gap": same,
        "jac_gap": error,
        "mass_gap": total,
        "min_probability": minimum,
        "min_scaled_jacobian": lower,
        "fd_gap": gap,
        "loss": loss,
        "bound": bound,
        "sum": float(v.sum()),
        "jacobian_sum": float(jac.sum()),
    }


def performance(op, q, p, reps):
    gpu = q.is_cuda

    def sync():
        if gpu:
            torch.cuda.synchronize()

    def evaluate(method):
        if method == "manual":
            with torch.no_grad():
                a, b, _ = op.fold(q, p, 0.002, 0.0625, PRICE, True)
        else:
            query = q.detach().requires_grad_(True)
            a = op.fold(query, p, 0.002, 0.0625)
            b = torch.autograd.grad(a.sum(), query)[0]
        if a.is_cuda != gpu or b.is_cuda != gpu:
            raise ArithmeticError("placement")
        return a.sum().detach(), b.sum().detach()

    out = {}
    for key in ("automatic", "manual"):
        for _ in range(2):
            evaluate(key)
        sync()
        if gpu:
            torch.cuda.reset_peak_memory_stats()
        times = []
        for _ in range(reps):
            start = time.perf_counter()
            pair = evaluate(key)
            sync()
            times.append(time.perf_counter() - start)
        out[key] = {
            "median_seconds": statistics.median(times),
            "range": [min(times), max(times)],
            "repeats": reps,
            "roots": len(q),
            "peak": torch.cuda.max_memory_allocated() if gpu else None,
            "checksum": [float(v) for v in pair],
        }
    return out


def run(device, n=4096, reps=9):
    torch.set_num_threads(1)
    gpu = device == "cuda"
    if gpu and (
        not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0)
    ):
        raise RuntimeError("T4 required")
    start = time.perf_counter()
    roots = Trees(device)
    q, p, d = sample(device, n)
    if len(q) < 257 or not all(x.is_cuda == gpu for x in (q, p, d)):
        raise ValueError("wrong device or sizes")
    cases = [
        compare(roots, q[:257], p[:257], d[:257], t, f)
        for t, f in (
            (0.0, 0.0),
            (0.01, 0.0),
            (0.002, 0.0625),
            (0.00025, 0.015625),
            (0.001, 1.0),
        )
    ]
    speed = performance(roots, q, p, reps)
    return {
        "torch": str(torch.__version__),
        "cuda": torch.version.cuda,
        "device": torch.cuda.get_device_name(0) if gpu else device,
        "gpu": gpu,
        "roots": 257,
        "nodes": len(roots.rows),
        "cases": cases,
        "benchmark": speed,
        "seconds": time.perf_counter() - start,
    }


if __name__ == "__main__":
    with Path("result.json").open("x") as fp:
        json.dump(run("cuda"), fp, sort_keys=True, allow_nan=False)
