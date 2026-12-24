"""A randomized four-frame continuous write. No probability or threshold in the carry."""

from math import isfinite
import torch
from roll_phase import run
from roll_mass import detector

WIDTH = 1 / 64
DELAYS = (0, 8, 64, 512, 4096)


def drive(p, u, width=WIDTH):
    if (
        not isfinite(width)
        or width <= 0
        or not torch.isfinite(p).all()
        or not torch.isfinite(u).all()
    ):
        raise ValueError("finite positive width and finite signals required")
    if p.min() < -1e-12 or p.max() > 1 + 1e-12 or u.min() < -width or u.max() > 1 + width:
        raise ValueError("probability or uniform variate outside the model")
    return 7 * torch.tanh((3 / width) * (p - u))


def issue(p, u, noise, state=None, width=WIDTH, amplitude=1.0):
    if noise.ndim != 3 or noise.shape[1] != 4 or noise.abs().max() > 0.2:
        raise ValueError("four valid write frames required")
    d = drive(p, u, width)
    if d.shape != noise[:, 0].shape:
        raise ValueError("write shape mismatch")
    return run(noise + amplitude * d[:, None], state, gain=9.0)[1]


def hold(z, noise):
    if noise.ndim != 3 or not noise.shape[1] or noise.abs().max() > 0.2:
        raise ValueError("hold disturbance exceeds the bound")
    return run(noise, z, gain=9.0)[1]


def value(state):
    return detector(state[0])


def endpoint(p, noise, width=WIDTH, *, state=None, amplitude=1.0):
    """Two conditional terminal trajectories for a scalar response, given the disturbance."""
    ys = []
    for edge in (-width, 1 + width):
        z = issue(p, torch.full_like(p, edge), noise[:, :4], state, width, amplitude)
        if noise.shape[1] > 4:
            z = hold(z, noise[:, 4:])
        ys.append(torch.stack([value(z), z[0]]))
    return (ys[0] - ys[1]) / (1 + 2 * width)


def draw(size, n, kind, rng, width=WIDTH):
    if not n > 0:
        raise ValueError("replica count")
    if kind == "center":
        if n != 1:
            raise ValueError("one fixed comparator")
        return torch.full((*size, n), 0.5, dtype=torch.float64)
    q = torch.rand((*size, n), generator=rng, dtype=torch.float64)
    if kind == "strata":
        q = (torch.arange(n) + q) / n
    elif kind != "uniform":
        raise ValueError("draw type")
    return q * (1 + 2 * width) - width
