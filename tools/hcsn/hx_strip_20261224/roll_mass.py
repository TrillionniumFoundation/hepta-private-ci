"""Propagate a discrete distribution of four physical states per destination bit."""

from typing import NamedTuple
import torch
from roll_phase import run


class Population(NamedTuple):
    mass: torch.Tensor  # (batch, slot, bit, atom)
    state: torch.Tensor  # (4, batch, slot * bit * atom)


def detector(b):
    """C1 plateau giving the exact basin indicator on both locked regions."""
    x = ((b + 0.20) / 0.40).clamp(0, 1)
    return (3 - 2 * x) * x.square()


def _check(p, bits):
    if (
        p.ndim != 3
        or bits.ndim != 3
        or min(p.shape) < 1
        or p.shape[2] != bits.shape[1]
        or len(p) != len(bits)
        or bits.shape[2] < 1
        or p.dtype not in (torch.float32, torch.float64)
        or not torch.isfinite(p).all()
        or not torch.isfinite(bits).all()
        or p.min() < 0
        or bits.abs().max() > 1
        or (p.sum(-1) - 1).abs().max() > (1e-10 if p.dtype == torch.float64 else 5e-6)
    ):
        raise ValueError("finite stochastic routing and values in [-1,1] required")


def marginal(p, new, old=None):
    """Lift analog means by conditionally independent signs within each candidate."""
    _check(p, new)

    def split(x):
        return torch.stack([(1 - x) * 0.5, (1 + x) * 0.5], -1)

    joint = split(new.to(p))
    if old is not None:
        if old.shape != new.shape or not torch.isfinite(old).all() or old.abs().max() > 1:
            raise ValueError("old value")
        joint = (split(old.to(p)).unsqueeze(-1) * joint.unsqueeze(-2)).flatten(-2)
    return (p @ joint.flatten(2)).unflatten(-1, joint.shape[-2:])


def _advance(x, prior):
    return run(x.flatten(2), prior, gain=9.0)[1]


def issue(p, new, noise, *, old=None, strength=7.0):
    """One or two four-frame writes. For two writes the latent assignment is shared."""
    mass = marginal(p, new, old)
    slots = mass.shape[1:-1]
    n = 8 if old is not None else 4
    if noise.shape != (len(p), n, *slots):
        raise ValueError("write noise shape")
    signs = p.new_tensor([-1, 1])
    if old is not None:
        signs = torch.stack((signs.repeat_interleave(2), signs.repeat(2)))
    else:
        signs = signs[None, :]
    d = strength * signs.repeat_interleave(4, dim=0)
    inp = noise.to(p).unsqueeze(-1) + d[None, :, None, None, :]
    return Population(mass, _advance(inp, None))


def hold(pop, noise):
    m, z = pop
    if noise.ndim != 4 or noise.shape[0] != m.shape[0] or noise.shape[2:] != m.shape[1:-1]:
        raise ValueError("hold noise shape")
    if not noise.shape[1]:
        return pop
    added = noise.to(m).unsqueeze(-1).expand(-1, -1, *m.shape[1:])
    return Population(m, _advance(added, z))


def read(pop):
    m, z = pop
    return (detector(z[0].reshape_as(m)) * m).sum(-1)


def mix(pop, rate, steps):
    """Uncontrolled replacement of a fraction of mass by uniform mass per step."""
    if not (0 <= rate <= 1 and isinstance(steps, int) and steps >= 0):
        raise ValueError("mass replacement parameters")
    m, z = pop
    keep = (1 - rate) ** steps
    return Population(m * keep + (1 - keep) / m.shape[-1], z)


def rollout(p, new, noise, *, old=None, chunk=64, strength=7.0):
    n = 8 if old is not None else 4
    if not isinstance(chunk, int) or chunk < 1 or noise.shape[1] < n:
        raise ValueError("insufficient frames or invalid chunk")
    pop = issue(p, new, noise[:, :n], old=old, strength=strength)
    for i in range(n, noise.shape[1], chunk):
        pop = hold(pop, noise[:, i : i + chunk])
    return pop
