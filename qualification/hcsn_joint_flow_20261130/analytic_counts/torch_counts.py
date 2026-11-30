"""Exact conditional count probabilities for a constant-coefficient future window."""

import torch


def _hit(distance, time, inward_speed, sigma):
    """Hit before time, allowing drift towards or away from the boundary."""
    available = time > 0
    t = torch.where(available, time, torch.ones_like(time))
    width = sigma * torch.sqrt(t)
    displacement = inward_speed * t
    standardized = (displacement - distance) / width
    image = (displacement + distance) / width
    root_two = 2.0**0.5
    direct = 0.5 * torch.erfc(-standardized / root_two)
    # Complete the square in the reflected term. The unused branch is also
    # evaluated by PyTorch, so keep both branch computations finite.
    reflected_right = 0.5 * torch.exp(-0.5 * standardized.square()) * torch.special.erfcx(
        image.clamp_min(0) / root_two
    )
    reflected_left = torch.exp((2 * inward_speed * distance / sigma.square()).clamp_max(0)) * (
        0.5 * torch.erfc(image / root_two)
    )
    probability = direct + torch.where(image >= 0, reflected_right, reflected_left)
    return torch.where(available, probability, torch.zeros_like(probability))


def window_count_tails(active, refractory_mass, grid, reset_gaps, horizon,
                       inward_speed, sigma, refractory_duration, remaining_refractory):
    """Return P(N>=1),...,P(N>=K) for each native cell.

    active has shape [..., M], refractory_mass [...], grid [M], reset_gaps
    [..., K] or [K]. For active cells gap j=0 is the reset distance after
    their first future event; refractory cells use gap 0 on leaving their
    current refractory period. All following maps agree on the event-indexed
    sequence of reset distances. All time, drift and noise arguments are
    broadcastable to refractory_mass. A population in refractory must have
    a known remaining delay (or be decomposed into cohorts of known delays).

    Grid and reset distances and sigma must be positive, masses nonnegative,
    each cell's active and refractory masses sum to one, and durations must
    be nonnegative. The routine keeps the inputs in the computation graph.
    """
    if active.ndim < 1 or grid.ndim != 1 or active.shape[-1] != len(grid):
        raise ValueError("Grid must match the active mass axis")
    if refractory_mass.shape != active.shape[:-1] or reset_gaps.shape[-1] == 0:
        raise ValueError("Invalid population or empty count horizon")
    def tensor(value):
        return torch.as_tensor(value, dtype=active.dtype, device=active.device)

    grid, gaps = tensor(grid), tensor(reset_gaps)
    horizon, speed, noise, dead, left = map(tensor, (horizon,inward_speed,sigma,refractory_duration,remaining_refractory))
    if not bool((noise>0).all() and (grid>0).all() and (gaps>0).all()):
        raise ValueError("Strictly positive noise and continuation distances required")
    if not bool((dead>=0).all() and (left>=0).all() and (horizon>=0).all()):
        raise ValueError("Nonnegative durations required")
    if active.dtype not in (torch.float32, torch.float64):
        raise TypeError("Use float32 or float64 population arithmetic")
    if not bool((active>=0).all() and (refractory_mass>=0).all()) or not torch.allclose(
            active.sum(-1)+refractory_mass, torch.ones_like(refractory_mass), atol=1e-5, rtol=1e-5):
        raise ValueError("Population masses must be nonnegative and normalized")

    cumulative = gaps.cumsum(-1)
    previous = torch.cat((torch.zeros_like(cumulative[..., :1]), cumulative[..., :-1]), dim=-1)
    k = torch.arange(gaps.shape[-1], dtype=active.dtype, device=active.device)
    clock = horizon[..., None] - dead[..., None] * k
    distances = grid[:,None] + previous.unsqueeze(-2)
    active_prob = _hit(distances, clock.unsqueeze(-2), speed[...,None,None], noise[...,None,None])
    inactive_prob = _hit(cumulative, clock-left[...,None], speed[...,None], noise[...,None])
    return (active.unsqueeze(-1)*active_prob).sum(-2) + refractory_mass.unsqueeze(-1)*inactive_prob
