"""T4 first exit and terminal retention. Use the scalar pressure subsystem only."""

import json
from pathlib import Path
import time

import torch
from torch.nn.functional import grid_sample

from quotes import DQ, Q0, velocity

CENTER_DRIVE = 2.1572741450212807e-05
GAINS = [3.2, 4.0, 6.0]
SIGMAS = [0.04, 0.08, 0.12, 0.16]
CHECKPOINTS = [16, 64, 256, 1024, 2048]


@torch.no_grad()
def experiment(device, n, checkpoints, resolution):
    gpu = device == "cuda"
    torch.manual_seed(251225)
    if gpu and (
        not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0)
    ):
        raise ValueError("need a real T4")
    d = torch.device(device)
    x = torch.arange(16, device=d, dtype=torch.float32)
    proof = (x @ x).item()
    if proof != 1240.0 or (gpu and not x.is_cuda):
        raise ValueError("device proof")
    t0 = time.perf_counter()
    axis = torch.linspace(-1, 1, resolution, device=d, dtype=torch.float64)
    table = velocity(3 * axis[None, :], Q0 + DQ * axis[:, None]).float()[None, None]

    def evaluate(z, pressure):
        coords = torch.stack((z / 3, pressure), dim=-1).reshape(1, -1, 1, 2)
        return grid_sample(
            table, coords, padding_mode="border", align_corners=True
        ).view_as(z)

    probe = torch.rand((2, 131072), device=d, dtype=torch.float32) * 2 - 1
    trial = evaluate(3 * probe[0], probe[1])
    oracle = velocity(3 * probe[0].double(), Q0 + DQ * probe[1].double())
    error = (trial.double() - oracle).abs().max().item()
    if not error < 1e-4:
        raise ValueError(("interpolation", error))
    k = torch.tensor(GAINS, device=d)[:, None, None, None]
    sigma = torch.tensor(SIGMAS, device=d)[None, :, None, None]
    sign = torch.tensor([-1.0, 1.0], device=d)[None, None, :, None]
    m = torch.zeros((len(GAINS), len(SIGMAS), 2, n), device=d)
    for _ in range(16):
        m = 0.5 * m + evaluate((0.3 * sign).expand_as(m), torch.tanh(k * m)) - 0.5
    if not (m * sign > 0).all():
        raise ValueError("initialization")
    initial = m[:, 0, :, 0].tolist()
    lost = torch.zeros_like(m, dtype=torch.bool)
    records = []
    biggest = m.new_zeros(())
    for t in range(1, max(checkpoints) + 1):
        u = CENTER_DRIVE + sigma * torch.randn_like(m)
        biggest = torch.maximum(biggest, u.abs().amax())
        m = 0.5 * m + evaluate(u, torch.tanh(k * m)) - 0.5
        wrong = m * sign <= 0.0
        lost |= wrong
        if t in checkpoints:
            if not (m.abs() <= 1.00001).all():
                raise ArithmeticError("pressure")
            records.append(
                dict(
                    frames=t,
                    exits=lost.sum(-1).tolist(),
                    terminal=wrong.sum(-1).tolist(),
                    mean=m.mean(-1).tolist(),
                )
            )
    if biggest.item() > 3.0:
        raise ArithmeticError("drive out of grid")
    return dict(
        device=str(m.device),
        gpu=torch.cuda.get_device_name(0) if gpu else None,
        torch=torch.__version__,
        probe=proof,
        seconds=time.perf_counter() - t0,
        seed=251225,
        draws_per_condition=n,
        signs=[-1, 1],
        gains=GAINS,
        sigma=SIGMAS,
        initial=initial,
        resolution=resolution,
        test_error=error,
        max_abs_drive=biggest.item(),
        records=records,
    )


if __name__ == "__main__":
    Path("noise.json").write_text(
        json.dumps(experiment("cuda", 4096, CHECKPOINTS, 1025), allow_nan=False)
    )
