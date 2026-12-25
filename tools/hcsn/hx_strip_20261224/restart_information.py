"""Importance sampling the Fisher trace of time contrasts with analytic double prices."""

import json
from pathlib import Path
import sys
import torch
import restart_log as pricing

T = 128
D = 4
RHO = 0.99
N = 2048
SIG = 0.35
VAR = 0.25
M = 2048
REPEATS = 32
SEEDS = (9563, 14779, 72847, 91771)


def sample(g, m):
    def gaussian(*size):
        return torch.randn(size, dtype=torch.double, generator=g)

    row = torch.arange(m)
    time = torch.randint(T, (m,), generator=g)
    col = torch.randint(D, (m,), generator=g)
    # Tilt a random cell by its square. Resample the shared Gaussian from its conditional.
    value = gaussian(m, 3).norm(dim=1) * gaussian(m).sign()
    a, b = RHO**0.5, (1 - RHO) ** 0.5
    shared = gaussian(m, D)
    shared[row, col] = a * value + b * gaussian(m)
    x = a * shared[:, None] + b * gaussian(m, T, D)
    x[row, time, col] = value
    w = gaussian(m, T, D) * VAR**0.5
    u = (x * w).sum(-1, keepdim=True).requires_grad_()
    p = pricing.transmit(u)
    grad = torch.autograd.grad(p.sum(), u)[0]
    assert float(grad.min()) >= 0.63 and float(grad.max()) <= 2.000000001
    norm = x.square().sum((1, 2))

    def stat(g):
        q = x * g
        return (q - q.mean(1, keepdim=True)).square().sum((1, 2)) / norm

    result = stat(grad)
    linear = stat(1.0)
    assert result.min() >= 0 and result.max() <= 4.0
    return dict(
        m=m,
        first=float(result.sum()),
        second=float(result.square().sum()),
        maximum=float(result.max()),
        minimum=float(result.min()),
        low=float(grad.min()),
        high=float(grad.max()),
        linear=float(linear.sum()),
        linear2=float(linear.square().sum()),
        norm=float(norm.mean()),
    )


def run(idx):
    seed = SEEDS[idx]
    torch.set_num_threads(1)
    g = torch.Generator().manual_seed(seed)
    rows = []
    for i in range(REPEATS):
        a = sample(g, M)
        rows.append(a)
        if i % 4 == 0:
            print(idx, i, a["first"] / M, a["linear"] / M, flush=True)
    doc = dict(seed=seed, frames=T, inputs=D, rho=RHO, weight_var=VAR, rows=rows)
    Path(f"probe_info_{idx}.json").write_text(json.dumps(doc, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    run(int(sys.argv[1]))
