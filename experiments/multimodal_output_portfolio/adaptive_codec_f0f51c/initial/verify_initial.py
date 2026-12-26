"""Finite-horizon state recovery, paired sensitivities and held-out synthetic training."""

import json
import math
import time
from pathlib import Path

import torch

from boundary import DTYPE, LOW, SPAN, Evolution, constrained
from trajectory import BATCH, MORE, SEEDS, TEST, TRAIN, WARM, trial, world

TRAIN_SEED = 275991
TEST_SEED = 731094


def gap(x, y):
    z = float((x - y).detach().abs().amax())
    if not math.isfinite(z):
        raise ArithmeticError("nonfinite")
    return z


def qualification(device, n=256):
    generator = torch.Generator().manual_seed(2718)

    def draw(*shape):
        return torch.rand(shape, generator=generator, dtype=DTYPE).to(device)

    x = LOW + SPAN * draw(n, 8)
    x[0] = LOW
    x[1] = LOW + SPAN
    y = LOW + SPAN * draw(n, 8)
    denom = (x - y).abs().amax(1)
    entries = []
    for size in (0.0, 0.8, 4.0, 16.0):
        net = Evolution("H").to(device)
        with torch.no_grad():
            net.raw.copy_(size * (2 * draw(68) - 1))
            params = constrained(net.raw)
            actual = float(torch.nn.functional.softplus(params[28:44]).amax())
            strength = float(
                torch.cat(
                    (
                        params[44:48].abs(),
                        params[48:52].abs() + params[52:68].reshape(4, 4).abs().sum(1),
                    )
                ).max()
            )
            if not actual <= 0.125 or strength > 1 + 1e-14:
                raise ArithmeticError("constraints")
            a = net.advance(x)
            b = net.advance(y)
            if a.min() < LOW - 1e-14 or a.max() > LOW + SPAN + 1e-14:
                raise ValueError("inadmissible")
            ratio = (a - b).abs().amax(2) / denom
            err = gap(net.recover(a[-1]), x)
            if err > 1e-10 or ratio.min() < 0.17 or ratio.max() > 1.1:
                raise ArithmeticError(("recovery", err))
        points = x[2:14].detach().clone().requires_grad_(True)
        out = net.advance(points)[-1]
        matrix = torch.stack(
            [
                torch.autograd.grad(out[:, i].sum(), points, retain_graph=True)[0]
                for i in range(8)
            ],
            1,
        )
        inv = torch.linalg.inv(matrix)
        upper = float(matrix.abs().sum(2).max())
        lower = float(1 / inv.abs().sum(2).max())
        if not (upper < 1.10 and lower > 0.17):
            raise ArithmeticError("jacobian")
        direction = 2 * draw(*points.shape) - 1
        limit = float(torch.minimum(points - LOW, LOW + SPAN - points).detach().amin())
        d = min(1e-5, limit / 3)
        if d < 1e-8:
            raise ArithmeticError("small radius")
        with torch.no_grad():
            fd = (
                net.advance(points + d * direction)[-1]
                - net.advance(points - d * direction)[-1]
            ) / (2 * d)
            jac = gap(fd, (matrix @ direction.unsqueeze(2)).squeeze(2))
            if jac > 1e-7:
                raise ArithmeticError("gradient")
        entries.append(
            {
                "scale": size,
                "max_gain": actual,
                "feedback": strength,
                "pairs": n,
                "ratio": [float(ratio.min()), float(ratio.max())],
                "jacobians": len(points),
                "jacobian_inf": [lower, upper],
                "inverse_error": err,
                "directional_error": jac,
                "fd": d,
            }
        )
    return entries


def run(device):
    torch.set_num_threads(1)
    gpu = device == "cuda"
    if gpu and (
        not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0)
    ):
        raise RuntimeError("T4 required")
    if gpu:
        torch.cuda.reset_peak_memory_stats()
    start = time.perf_counter()
    train = world(TRAIN, TRAIN_SEED, device)
    test = world(TEST, TEST_SEED, device)
    if not all(a.is_cuda == gpu for a in (*train, *test)):
        raise ArithmeticError("placement")
    result = {
        "train": TRAIN,
        "test": TEST,
        "train_seed": TRAIN_SEED,
        "test_seed": TEST_SEED,
        "batch": BATCH,
        "warm": WARM,
        "more": MORE,
        "torch": str(torch.__version__),
        "device": torch.cuda.get_device_name(0) if gpu else "cpu",
        "cuda": torch.version.cuda,
        "qualification": qualification(device),
        "trials": [],
    }
    for seed, order in zip(SEEDS, ("HRF", "RFH", "FHR"), strict=True):
        for kind in order:
            row = trial(device, train, test, seed, kind)
            result["trials"].append(row)
            print(seed, kind, row["S"]["test"]["J"], row["E"]["test"]["J"], flush=True)
    result["seconds"] = time.perf_counter() - start
    if gpu:
        torch.cuda.synchronize()
        result["peak"] = torch.cuda.max_memory_allocated()
    return result


if __name__ == "__main__":
    with Path("result.json").open("x") as file:
        json.dump(run("cuda"), file, sort_keys=True, allow_nan=False)
