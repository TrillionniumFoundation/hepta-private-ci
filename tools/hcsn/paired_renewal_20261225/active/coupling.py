"""Common-noise first crossing, two-state discrimination and rewrite difficulty."""

from pathlib import Path
import json
import time
import numpy as np
import torch
from torch.nn.functional import grid_sample
from first_exit import prepare
from noise_gpu import CENTER_DRIVE, GAINS, SIGMAS, CHECKPOINTS
from quotes import velocity, Q0, DQ


@torch.inference_mode()
def run(n=8192):
    torch.set_num_threads(1)
    t0 = time.perf_counter()
    # Rescale the range and use FP64 for a second implementation, with the SAME
    # innovation in both initial states and all gains. Distinct paths within each cell.
    a = torch.linspace(-1, 1, 769, dtype=torch.float64)
    grid = velocity(1.25 * a[None, :], Q0 + DQ * a[:, None])[None, None]
    rnd = np.random.default_rng(711453)

    def interpolate(z, u):
        coords = torch.stack(((u / 1.25).expand_as(z), z), -1).reshape(1, -1, 1, 2)
        return grid_sample(
            grid, coords, padding_mode="border", align_corners=True
        ).view_as(z)

    if (grid.diff(dim=-1) < -1e-12).any() or (grid.diff(dim=-2) < -1e-12).any():
        raise ArithmeticError("monotonicity")
    z = torch.from_numpy(rnd.uniform(-1, 1, size=(2, 100000)))
    error = float(
        (interpolate(z[0], 1.25 * z[1]) - velocity(1.25 * z[1], Q0 + DQ * z[0]))
        .abs()
        .max()
    )
    if error > 1.0e-5:
        raise ArithmeticError(error)
    k = torch.tensor(GAINS, dtype=a.dtype)[:, None, None]
    sign = torch.tensor([-1, 1], dtype=a.dtype)[None, :, None]
    initial = torch.from_numpy(prepare(GAINS))[:, :, None]
    records = []
    maximum = 0.0
    for sigma in SIGMAS:
        m = initial.repeat(1, 1, n)
        lost = torch.zeros_like(m, dtype=torch.bool)
        for t in range(1, max(CHECKPOINTS) + 1):
            u = torch.from_numpy(rnd.normal(CENTER_DRIVE, sigma, n))
            maximum = max(maximum, u.abs().max().item())
            m = m * 0.5 + interpolate(torch.tanh(k * m), u) - 0.5
            wrong = m * sign <= 0
            lost |= wrong
            if (lost[1:] & ~lost[:-1]).any() or (m[:, 1] < m[:, 0] - 1e-12).any():
                raise ArithmeticError("coupling")
            if t in CHECKPOINTS:
                records.append(
                    dict(
                        sigma=sigma,
                        t=t,
                        first=lost.sum(-1).tolist(),
                        terminal=wrong.sum(-1).tolist(),
                        either_first=lost.any(dim=1).sum(-1).tolist(),
                        separate=(~wrong.any(1)).sum(-1).tolist(),
                    )
                )
        print(
            sigma,
            records[-1]["first"],
            records[-1]["separate"],
            round(time.perf_counter() - t0, 2),
            flush=True,
        )
    if maximum > 1.25:
        raise ArithmeticError("grid exceeded")
    writes = []
    for drive in [0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5]:
        m = initial.clone()
        first = torch.zeros_like(m, dtype=torch.int64)
        for t in range(1, 129):
            m = m * 0.5 + interpolate(torch.tanh(k * m), -drive * sign) - 0.5
            first = torch.where((m * sign <= 0) & (first == 0), t, first)
        writes.append(dict(opposite=drive, frames=first[:, :, 0].tolist()))
    return dict(
        n=n,
        device="cpu",
        gains=GAINS,
        signs=[-1, 1],
        max_error=error,
        max_input=maximum,
        records=records,
        write_horizon=128,
        write=writes,
        seconds=time.perf_counter() - t0,
    )


if __name__ == "__main__":
    Path("coupling.json").write_text(
        json.dumps(run(), allow_nan=False, separators=(",", ":")) + "\n"
    )
