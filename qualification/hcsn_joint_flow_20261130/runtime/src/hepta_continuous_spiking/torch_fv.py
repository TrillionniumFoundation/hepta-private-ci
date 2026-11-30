# Relative package imports adapted for redistribution.
"""Differentiable finite-volume transport for the pinned HCSN reference network."""
import torch
from torch import nn
from torch.nn import functional as F

from .network import HeptaContinuousSpikingNetwork, PopulationCell


def bernoulli_flux(z):
    """Exponential fitting with analytic continuation at zero and stable tails."""
    small = z.abs() < .01
    compact = torch.where(small, z, torch.zeros_like(z))
    series = 1 - compact/2 + compact.square()/12 - compact.pow(4)/720 + compact.pow(6)/30240
    safe = torch.where(small, torch.ones_like(z), z)
    magnitude = safe.abs()
    factor = magnitude / -torch.expm1(-magnitude)
    regular = torch.where(safe > 0, factor * torch.exp(-magnitude), factor)
    return torch.where(small, series, regular)


class FiniteVolumeCell(PopulationCell):
    """Keep reference prices, grid, recurrent dynamics, delay and parameter names.

    The finite volume of each node extends between adjacent midpoints.
    The first volume reaches the absorbing wall at zero. At the last right
    half step the imposed no-outflow boundary reflects the population.
    """
    def generator(self, drift):
        grid = self.grid.to(torch.float64)
        mu = drift.to(torch.float64).unsqueeze(-1)
        diffusivity = self.sigma**2 / 2
        steps = torch.diff(grid)
        faces = torch.cat((grid.new_zeros(1), (grid[1:]+grid[:-1])/2,
                           (grid[-1]+steps[-1]/2).reshape(1)))
        volumes = torch.diff(faces)
        right = diffusivity / (volumes[:-1]*steps) * bernoulli_flux(-mu*steps/diffusivity)
        left_distance = torch.cat((grid[:1], steps))
        left = diffusivity / (volumes * left_distance) * bernoulli_flux(mu*left_distance/diffusivity)
        # State zero is an absorbing first-hit state. All other rows
        # correspond to the original reference grid in its saved order.
        upper = F.pad(right, (1, 0))
        diagonal = -F.pad(upper, (0, 1)) - F.pad(left, (1, 0))
        return (torch.diag_embed(upper, offset=1) + torch.diag_embed(left, offset=-1)
                + torch.diag_embed(diagonal))

    def _transport(self, active, drift):
        transition = torch.linalg.matrix_exp(self.dt * self.generator(drift))
        initial = F.pad(active.to(torch.float64), (1, 0))
        propagated = (initial.unsqueeze(-2) @ transition).squeeze(-2).to(active.dtype)
        return propagated[..., 1:], propagated[..., 0]


class FiniteVolumeHeptaNetwork(HeptaContinuousSpikingNetwork):
    """State-dict and call compatible with the #7284 reference architecture."""
    def __init__(self, input_size, width, outputs, *, layers=2, **cell_kwargs):
        nn.Module.__init__(self)
        if layers < 1 or outputs < 1:
            raise ValueError('Require at least one hidden layer and one output')
        self.cells = nn.ModuleList(FiniteVolumeCell(input_size if i==0 else width,
                                                  width, **cell_kwargs) for i in range(layers))
        self.head = nn.Linear(4*width, outputs, dtype=self.cells[0].grid.dtype)
