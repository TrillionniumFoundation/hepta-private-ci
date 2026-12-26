"""Differentiable killed-semigroup quadrature for deterministic boundary paths.

Autograd differentiates finite spatial quadrature, with no surrogate threshold
derivative. Spatial refinement qualifies the continuous-integral approximation.
Time knots and quadrature domain are fixed throughout differentiation.
"""

import math
import torch
from moving_boundary import (
    MAX_STANDARDIZED_ARGUMENT,
    MIN_DIFFUSION_SCALE,
    NUMERICAL_MASS_TOLERANCE,
    quadrature_grid,
)


def _log_erfcx_nonnegative(argument):
    # Native erfcx backward subtracts nearly equal terms at large arguments.
    # Ten asymptotic terms at z>=16 give truncation below binary64 roundoff.
    large = argument >= 16
    safe = torch.where(large, argument, torch.full_like(argument, 16.0))
    inverse_square = safe.reciprocal().square()
    coefficient = 1.0
    coefficients = []
    for order in range(1, 11):
        coefficient *= -(2 * order - 1) / 2
        coefficients.append(coefficient)
    correction = torch.zeros_like(safe)
    for coefficient in reversed(coefficients):
        correction = (correction + coefficient) * inverse_square
    asymptotic = -0.5 * math.log(math.pi) - safe.log() + torch.log1p(correction)
    direct = torch.log(
        torch.special.erfcx(torch.where(large, torch.zeros_like(argument), argument))
    )
    return torch.where(large, asymptotic, direct)


def _log_normal_cdf(argument):
    negative = argument < 0
    below = torch.where(negative, argument, torch.zeros_like(argument))
    above = torch.where(negative, torch.zeros_like(argument), argument)
    return torch.where(
        negative,
        -0.5 * below.square()
        - math.log(2.0)
        + _log_erfcx_nonnegative(-below / math.sqrt(2)),
        torch.special.log_ndtr(above),
    )


def _diffusion_scale(distance, drift, sigma, duration):
    scale = sigma * torch.sqrt(duration)
    standardized = torch.maximum(
        ((distance + drift * duration) / scale).abs(),
        ((distance - drift * duration) / scale).abs(),
    )
    if (
        not torch.isfinite(scale).all()
        or torch.any(sigma < MIN_DIFFUSION_SCALE)
        or torch.any(sigma > MAX_STANDARDIZED_ARGUMENT)
        or torch.any(scale < MIN_DIFFUSION_SCALE)
        or torch.any(scale > MAX_STANDARDIZED_ARGUMENT)
        or not torch.isfinite(standardized).all()
        or torch.any(standardized > MAX_STANDARDIZED_ARGUMENT)
    ):
        raise ArithmeticError(
            "diffusion lies outside the supported binary64 arithmetic domain"
        )
    return scale


def hit_and_survival(distance, drift, sigma, duration):
    scale = _diffusion_scale(distance, drift, sigma, duration)
    z = (distance + drift * duration) / scale
    tail_argument = (distance - drift * duration) / scale
    reflected = torch.where(
        tail_argument >= 0,
        -0.5 * z.square()
        - math.log(2.0)
        + _log_erfcx_nonnegative(torch.clamp_min(tail_argument, 0) / math.sqrt(2)),
        -2
        * torch.where(tail_argument < 0, drift, torch.zeros_like(drift))
        * distance
        / sigma.square()
        + _log_normal_cdf(
            torch.where(
                tail_argument < 0, -tail_argument, torch.zeros_like(tail_argument)
            )
        ),
    )
    hit = torch.exp(torch.logaddexp(_log_normal_cdf(-z), reflected))
    normal_log = _log_normal_cdf(z)
    survival = torch.exp(normal_log) * (-torch.expm1(reflected - normal_log))
    return hit, survival


def discounted_hit(distance, drift, sigma, duration, discount):
    if discount == 0:
        return hit_and_survival(distance, drift, sigma, duration)[0]
    root = torch.hypot(drift, math.sqrt(2 * discount) * sigma)
    scale = _diffusion_scale(distance, drift, sigma, duration)
    correction = 2 * discount * scale / (root + drift.abs())
    first_argument = (distance + drift.abs() * duration) / scale + correction
    tail_argument = (distance - drift.abs() * duration) / scale - correction
    common = (
        -0.5 * ((distance + drift * duration) / scale).square() - discount * duration
    )
    first = (
        common - math.log(2.0) + _log_erfcx_nonnegative(first_argument / math.sqrt(2))
    )
    denominator = torch.where(drift < 0, root - drift, torch.ones_like(root))
    decay = torch.where(
        drift < 0,
        2 * discount / denominator,
        torch.where(drift >= 0, root + drift, torch.zeros_like(root)) / sigma.square(),
    )
    second = torch.where(
        tail_argument >= 0,
        common
        - math.log(2.0)
        + _log_erfcx_nonnegative(torch.clamp_min(tail_argument, 0) / math.sqrt(2)),
        -decay * distance
        + _log_normal_cdf(
            torch.where(
                tail_argument < 0, -tail_argument, torch.zeros_like(tail_argument)
            )
        ),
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
    Binary64 arithmetic-domain guards reject extreme scales; accepted inputs
    still require the declared grid refinement and derivative qualification.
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
        # An already-stopped row has no future dynamics. Keep inactive rows
        # inside the arithmetic domain without altering any live diffusion.
        sigma = torch.where(stopped, torch.ones_like(sigma), sigma)
        drift = torch.where(stopped, torch.zeros_like(drift), drift)
        boundary = torch.where(stopped[..., None], torch.zeros_like(boundary), boundary)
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
