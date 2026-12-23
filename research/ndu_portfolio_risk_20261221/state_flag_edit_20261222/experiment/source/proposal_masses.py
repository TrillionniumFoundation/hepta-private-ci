"""Explicit ideal-P weights or exact midpoint-cell masses for a rounded CDF."""
import torch
from coupled_uniforms import GRID_SIZE
from path_math import finite, require

PROFILES = ('ideal_p', 'midpoint_q_integrand')


def cells_below(boundary, grid_size):
    """Count (cell + 1/2)/Q < boundary using the exact binary64 ratio."""
    if type(grid_size) is not int or grid_size < 1 or grid_size & (grid_size - 1):
        raise ValueError('Grid size must be a positive power of two')
    if not 0 <= boundary <= 1:
        raise ValueError('CDF boundary outside [0,1]')
    numerator, denominator = float(boundary).as_integer_ratio()
    count = -((-(2 * grid_size * numerator - denominator)) // (2 * denominator))
    return min(grid_size, max(0, count))


def midpoint_masses(probability, grid_size=GRID_SIZE):
    """No derivative through the actual finite proposal; positive p may have q=0."""
    finite(probability, 'midpoint probability')
    require(probability.ndim == 2 and len(probability) > 0 and probability.shape[1] > 0
            and ((probability >= 0) & (probability <= 1)).all()
            and ((probability.sum(-1)-1).abs() <= 2e-13).all(), 'Midpoint probability layout')
    require(type(grid_size) is int and 1 <= grid_size <= GRID_SIZE
            and grid_size & (grid_size-1) == 0, 'Bounded power-of-two grid')
    p = probability.detach()
    cdf = p.cumsum(-1)
    cdf = cdf / cdf[:, -1:]
    lower = torch.cat((torch.zeros_like(cdf[:, :1]), cdf[:, :-1]), -1)
    width = cdf-lower
    positive = p > 0
    require(torch.isfinite(cdf).all() and (cdf[:, -1] == 1).all()
            and (width[positive] > 0).all() and (width[~positive] == 0).all(),
            'Positive CDF interval disappeared', probability=p, cdf=cdf)
    endpoints = torch.tensor([[cells_below(x, grid_size) for x in row]
                              for row in cdf.tolist()], dtype=torch.int64)
    counts = endpoints-torch.cat((torch.zeros_like(endpoints[:, :1]), endpoints[:, :-1]), -1)
    require((counts >= 0).all() and (counts.sum(-1) == grid_size).all()
            and (counts[~positive] == 0).all(), 'Midpoint cell inventory')
    mass = counts.to(torch.float64)/grid_size
    return dict(mass=mass, counts=counts, cdf=cdf, grid_size=grid_size,
                positive_p_zero_q=positive & (counts == 0))


def weights(probability, profile, grid_size=GRID_SIZE):
    require(profile in PROFILES, 'Unknown conditional credit profile')
    if profile == 'ideal_p':
        finite(probability, 'ideal local probability')
        require(probability.ndim == 2 and ((probability >= 0) & (probability <= 1)).all()
                and ((probability.sum(-1)-1).abs() <= 2e-13).all(), 'Ideal probability layout')
        return dict(mass=probability.detach(), counts=None, cdf=None, grid_size=None,
                    positive_p_zero_q=None)
    return midpoint_masses(probability, grid_size)
