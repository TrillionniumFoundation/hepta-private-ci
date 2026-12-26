"""Search periodic velocity sequences for unstable causal inverse derivatives. No data files."""

import json
import math
import hashlib
from pathlib import Path
from time import perf_counter
import torch


def growth(v, coefficient):
    x = 2 * math.pi * v
    a = x.roll(1, -1)
    b = a + x.roll(2, -1)
    j = (a + x).cos()
    k = (b + x).cos()
    e = k - b.cos()
    d = 1 + coefficient * (x.cos() + j + k)
    s = -coefficient / d
    p = s * (j - a.cos() + e)
    q = s * e
    u, w, y, z = 1.0, 0.0, 0.0, 1.0
    for g, h in zip(p.unbind(-1), q.unbind(-1)):
        u, w, y, z = g * u + h * y, g * w + h * z, u, w
    trace = u + z
    det = u * z - w * y
    disc = trace.square() - 4 * det
    ev = torch.where(
        disc < 0,
        det.clamp_min(0).sqrt(),
        0.5 * (trace.abs() + disc.clamp_min(0).sqrt()),
    )
    return ev ** (1.0 / v.shape[-1])


def sweep(device, periods, starts, iterations):
    seed = 305771
    c = (
        torch.tensor(
            [
                sign * q
                for sign in [1.0, -1.0]
                for q in [0.25, 0.5, 0.75, 0.85, 0.90, 0.95]
            ],
            dtype=torch.float64,
            device=device,
        )[:, None, None]
        / 3.0
    )
    out = []
    gen = torch.Generator(device=device).manual_seed(seed)
    for t in periods:
        x = torch.rand(len(c), starts, t, device=device, dtype=c.dtype, generator=gen)
        first = growth(x, c)
        best = first.clone()
        for it in range(iterations):
            radius = 0.20 * 0.0001 ** (it / iterations)
            trial = (
                x
                + radius
                * torch.randn(x.shape, dtype=c.dtype, device=device, generator=gen)
            ).remainder(1.0)
            score = growth(trial, c)
            x = torch.where((score > best)[..., None], trial, x)
            best = torch.maximum(best, score)
        values, ids = best.max(-1)
        v = x[torch.arange(len(c), device=device), ids]
        if not torch.isfinite(values).all():
            raise ArithmeticError("nonfinite growth")
        out.append(
            dict(
                period=t,
                before=first.max(-1).values.tolist(),
                per_step=values.tolist(),
                velocities=v.tolist(),
                above_one=(best > 1.000001).sum(-1).tolist(),
            )
        )
    return dict(
        seed=seed,
        rho=(3 * c).flatten().tolist(),
        iterations=iterations,
        starts=starts,
        profiles=out,
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    dev = torch.device("cuda")
    model = torch.cuda.get_device_name(0)
    if "T4" not in model:
        raise RuntimeError("T4 required")
    x = torch.arange(517, device=dev, dtype=torch.long)
    reduction = int((x * x).sum())
    assert reduction == sum(i * i for i in range(517))
    torch.cuda.synchronize()
    clock = perf_counter()
    out = sweep(dev, list(range(1, 11)), 2048, 224)
    torch.cuda.synchronize()
    out.update(
        elapsed=perf_counter() - clock,
        device=str(dev),
        model=model,
        torch=str(torch.__version__),
        reduction=reduction,
        peak_bytes=int(torch.cuda.max_memory_allocated()),
        source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    )
    Path("phase_cuda.json").write_text(
        json.dumps(out, allow_nan=False, separators=(",", ":")) + "\n"
    )
