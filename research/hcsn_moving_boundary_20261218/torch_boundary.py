"""Differentiable killed-semigroup quadrature for deterministic boundary paths.

Autograd differentiates finite spatial quadrature, with no surrogate threshold
derivative. Spatial refinement qualifies the continuous-integral approximation.
Time knots and quadrature domain are fixed throughout differentiation.
"""

import math
import torch
from moving_boundary import NUMERICAL_MASS_TOLERANCE, quadrature_grid


def hit_and_survival(distance, drift, sigma, duration):
    scale = sigma * torch.sqrt(duration)
    z = (distance + drift * duration) / scale
    tail_argument = (distance - drift * duration) / scale
    reflected = torch.where(
        tail_argument >= 0,
        -0.5 * z.square()
        - math.log(2.0)
        + torch.log(
            torch.special.erfcx(torch.clamp_min(tail_argument, 0) / math.sqrt(2))
        ),
        -2 * drift * distance / sigma.square() + torch.special.log_ndtr(-tail_argument),
    )
    hit = torch.exp(torch.logaddexp(torch.special.log_ndtr(-z), reflected))
    normal_log = torch.special.log_ndtr(z)
    survival = torch.exp(normal_log) * (-torch.expm1(reflected - normal_log))
    return hit, survival


def discounted_hit(distance, drift, sigma, duration, discount):
    if discount == 0:
        return hit_and_survival(distance, drift, sigma, duration)[0]
    root = torch.hypot(drift, math.sqrt(2 * discount) * sigma)
    scale = sigma * torch.sqrt(duration)
    common = (
        -0.5 * ((distance + drift * duration) / scale).square() - discount * duration
    )
    first = (
        common
        - math.log(2.0)
        + torch.log(
            torch.special.erfcx((distance + root * duration) / (scale * math.sqrt(2)))
        )
    )
    tail_argument = (distance - root * duration) / scale
    denominator = torch.where(drift < 0, root - drift, torch.ones_like(root))
    decay = torch.where(
        drift < 0, 2 * discount / denominator, (root + drift) / sigma.square()
    )
    second = torch.where(
        tail_argument >= 0,
        common
        - math.log(2.0)
        + torch.log(
            torch.special.erfcx(torch.clamp_min(tail_argument, 0) / math.sqrt(2))
        ),
        -decay * distance + torch.special.log_ndtr(-tail_argument),
    )
    return torch.exp(torch.logaddexp(first, second))


def killed_kernel(source, target, drift, sigma, duration):
    variance = sigma.square() * duration
    normal = torch.exp(-(target - source - drift * duration).square() / (2 * variance))
    return (
        normal
        / torch.sqrt(2 * math.pi * variance)
        * (-torch.expm1(-2 * source * target / variance))
    )


class MovingBoundary(torch.nn.Module):
    """Batchable risk layer returning (hit, survival, discounted hit).

    Boundary shape: (..., number_of_knots); other inputs broadcast to its
    batch shape. Already-stopped states return (1, 0, 1). Derivatives are
    qualified away from initial contact. Coordinates are absolute log values.
    """

    def __init__(self, times, *, nodes=128, cutoff=3.0, discount=0.0):
        super().__init__()
        times = torch.as_tensor(times, dtype=torch.float64)
        if (
            times.ndim != 1
            or len(times) < 2
            or times[0] != 0
            or not torch.isfinite(times).all()
            or not torch.all(times.diff() > 0)
        ):
            raise ValueError("times must be finite, increasing, and start at zero")
        if not math.isfinite(discount) or discount < 0:
            raise ValueError("discount must be finite and nonnegative")
        grid, weights = quadrature_grid(nodes, cutoff)
        self.register_buffer("times", times.clone())
        self.register_buffer("grid", torch.tensor(grid.copy(), dtype=torch.float64))
        self.register_buffer(
            "weights", torch.tensor(weights.copy(), dtype=torch.float64)
        )
        self.discount = float(discount)
        self.cutoff = float(cutoff)

    def forward(self, boundary, initial, drift, sigma):
        if boundary.ndim < 1 or boundary.shape[-1] != self.times.numel():
            raise ValueError("one boundary value is required per time knot")
        if boundary.dtype != self.grid.dtype or boundary.device != self.grid.device:
            raise ValueError("boundary dtype/device must match the layer")
        inputs = [
            torch.as_tensor(x, dtype=boundary.dtype, device=boundary.device)
            for x in (initial, drift, sigma)
        ]
        b0, initial, drift, sigma = torch.broadcast_tensors(boundary[..., 0], *inputs)
        if (
            not torch.isfinite(boundary).all()
            or any(not torch.isfinite(x).all() for x in (initial, drift, sigma))
            or not torch.all(sigma > 0)
        ):
            raise ValueError("finite inputs and sigma > 0 are required")
        boundary = boundary + torch.zeros_like(b0)[..., None]
        x0 = initial - b0
        stopped = x0 <= 0
        x = torch.where(stopped, torch.ones_like(x0), x0)
        duration = self.times.diff()
        relative_drift = drift[..., None] - boundary.diff(dim=-1) / duration
        hit, survival = hit_and_survival(x, relative_drift[..., 0], sigma, duration[0])
        discounted = discounted_hit(
            x, relative_drift[..., 0], sigma, duration[0], self.discount
        )
        if len(duration) > 1:
            density = killed_kernel(
                x[..., None],
                self.grid,
                relative_drift[..., 0, None],
                sigma[..., None],
                duration[0],
            )
            for step in range(1, len(duration)):
                rate = relative_drift[..., step, None]
                local_hit, local_survival = hit_and_survival(
                    self.grid, rate, sigma[..., None], duration[step]
                )
                mass = density * self.weights
                hit = hit + (mass * local_hit).sum(dim=-1)
                discounted = discounted + torch.exp(
                    -self.discount * self.times[step]
                ) * (
                    mass
                    * discounted_hit(
                        self.grid, rate, sigma[..., None], duration[step], self.discount
                    )
                ).sum(dim=-1)
                if step == len(duration) - 1:
                    survival = (mass * local_survival).sum(dim=-1)
                else:
                    transition = killed_kernel(
                        self.grid[:, None],
                        self.grid[None, :],
                        rate[..., None],
                        sigma[..., None, None],
                        duration[step],
                    )
                    density = torch.matmul(mass.unsqueeze(-2), transition).squeeze(-2)
        hit = torch.where(stopped, torch.ones_like(hit), hit)
        survival = torch.where(stopped, torch.zeros_like(survival), survival)
        discounted = torch.where(stopped, torch.ones_like(discounted), discounted)
        missing = 1 - hit - survival
        internal = self.times[1:-1]
        means = initial[..., None] + drift[..., None] * internal - boundary[..., 1:-1]
        tail = torch.special.ndtr(
            (means - self.cutoff) / (sigma[..., None] * torch.sqrt(internal))
        ).sum(dim=-1)
        if (
            not all(torch.isfinite(x).all() for x in (hit, survival, discounted))
            or torch.any(missing < -NUMERICAL_MASS_TOLERANCE)
            or torch.any(missing > tail + NUMERICAL_MASS_TOLERANCE)
            or torch.any(discounted > hit + NUMERICAL_MASS_TOLERANCE)
            or torch.any(hit < -1e-12)
            or torch.any(survival < -1e-12)
            or torch.any(hit > 1 + 1e-8)
            or torch.any(survival > 1 + 1e-8)
        ):
            raise ArithmeticError("quadrature mass failed; refine its spatial grid")
        return hit, survival, discounted
