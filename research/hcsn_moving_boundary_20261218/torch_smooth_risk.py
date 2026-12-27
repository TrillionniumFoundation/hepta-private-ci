"""Batched, differentiable C1 stopping risk for deterministic polygon paths.

The entire entry-flux normalization remains in the autograd graph. Time knots,
positive discount and quadrature profile are fixed. This is guarded FP64
quadrature, not a uniform error bound, a debt contract, or an endogenous-boundary
model. Already-stopped rows have value one and zero derivatives of that value.
Finite quadrature is not claimed exactly C1 at contact: independent right-side
values/derivatives and space-time refinement qualify its approximation.
"""

from dataclasses import dataclass
import math

import numpy as np
import torch

from torch_boundary import (
    MovingBoundary,
    _diffusion_scale,
    hit_and_survival,
    killed_kernel,
)


def _affine_survival_slope(drift, sigma, duration):
    """Positive right entrance slope, with stable negative-drift derivatives."""
    scale = _diffusion_scale(torch.zeros_like(drift), drift, sigma, duration)
    z = drift * torch.sqrt(duration) / sigma
    large_negative = z < -12
    safe = torch.where(large_negative, -z, torch.full_like(z, 12.0))
    inverse_square = safe.reciprocal().square()
    coefficients, coefficient = [], 1.0
    for order in range(1, 21):
        if order > 1:
            coefficient *= -(2 * order - 1)
        coefficients.append(coefficient)
    correction = torch.zeros_like(z)
    for coefficient in reversed(coefficients):
        correction = (correction + coefficient) * inverse_square
    asymptotic = torch.exp(-0.5 * safe.square()) * correction / math.sqrt(2 * math.pi)
    # Sanitize inactive expressions; erfc retains the small negative CDF tail.
    direct_z = torch.where(large_negative, torch.zeros_like(z), z)
    direct = torch.exp(-0.5 * direct_z.square()) / math.sqrt(2 * math.pi)
    direct = direct + direct_z * (0.5 * torch.erfc(-direct_z / math.sqrt(2)))
    return 2 * torch.where(large_negative, asymptotic, direct) / scale


@dataclass(frozen=True)
class TorchNormalization:
    survival_slope: torch.Tensor
    discounted_deficit_slope: torch.Tensor
    c_integral: torch.Tensor
    k: torch.Tensor
    one_minus_k: torch.Tensor
    positive_integral_relative_residual: torch.Tensor
    entry_max_relative_mass_jump: torch.Tensor
    minimum_sample_slope_difference: torch.Tensor
    evaluated: torch.Tensor


@dataclass(frozen=True)
class TorchSmoothRiskResult:
    value: torch.Tensor
    first_hit_probability: torch.Tensor
    discounted_hit: torch.Tensor
    normalization: TorchNormalization
    algebraic_relative_residual: torch.Tensor
    range_residual: torch.Tensor
    unallocated_mass: torch.Tensor


class TorchSmoothRiskChannel(torch.nn.Module):
    """P=(F-kG)/(1-k), with k computed from the same complete boundary path.

    Forward returns P; evaluate additionally returns graph-connected diagnostics.
    Boundary has shape (..., knots), and initial/drift/sigma broadcast with its
    batch shape. Initial and boundary use absolute log coordinates. Only FP64
    is supported. Derivatives concern the evaluated branch of fixed quadrature;
    no smoothness claim crosses rejection or asymptotic-approximation switches.

    Stopped rows skip future dynamics, return P=F=G=1, and have zero value
    derivatives, including at initial contact. Their normalization entries are
    zero sentinels with evaluated=False, not claimed physical coefficients.
    """

    def __init__(
        self,
        times,
        *,
        discount,
        nodes=192,
        time_nodes=32,
        cutoff=4.0,
        mass_tolerance=1e-8,
        minimum_gap=1e-6,
    ):
        super().__init__()
        if isinstance(discount, torch.Tensor) and (
            discount.requires_grad or discount.ndim != 0
        ):
            raise ValueError(
                "discount must be a fixed scalar, not a differentiable input"
            )
        discount = float(discount)
        times = torch.as_tensor(times, dtype=torch.float64)
        if times.requires_grad or times.ndim != 1 or not 2 <= len(times) <= 65:
            raise ValueError("fixed times with 1..64 positive segments are required")
        if (
            not all(math.isfinite(x) for x in (discount, mass_tolerance, minimum_gap))
            or discount <= 0
            or mass_tolerance <= 0
            or not 0 < minimum_gap < 1
        ):
            raise ValueError("positive discount/tolerance and gap in (0,1) required")
        if not isinstance(time_nodes, int) or not 8 <= time_nodes <= 128:
            raise ValueError("time_nodes must be an integer in [8,128]")
        if not isinstance(nodes, int) or not 16 <= nodes <= 512:
            raise ValueError("nodes must be an integer in [16,512]")
        self.passage = MovingBoundary(
            times, nodes=nodes, cutoff=cutoff, discount=discount
        )
        self.discount = float(discount)
        self.mass_tolerance = float(mass_tolerance)
        self.minimum_gap = float(minimum_gap)
        points, weights = np.polynomial.legendre.leggauss(time_nodes)
        points, weights = torch.tensor(points), torch.tensor(weights)
        local_times, local_weights = [], []
        for index, duration in enumerate(times.diff()):
            if index == 0:
                u = (points + 1) * torch.sqrt(duration) / 2
                local_times.append(u.square())
                local_weights.append(weights * torch.sqrt(duration) * u)
            else:
                local_times.append((points + 1) * duration / 2)
                local_weights.append(weights * duration / 2)
        self.register_buffer("local_times", torch.stack(local_times))
        sample_times = times[:-1, None] + self.local_times
        self.register_buffer(
            "discounted_weights",
            (
                torch.stack(local_weights) * torch.exp(-discount * sample_times)
            ).flatten(),
        )

    def _inputs(self, boundary, initial, drift, sigma):
        if (
            not isinstance(boundary, torch.Tensor)
            or boundary.ndim < 1
            or boundary.shape[-1] != self.passage.times.numel()
            or boundary.dtype != torch.float64
            or self.passage.grid.dtype != torch.float64
            or boundary.device != self.passage.grid.device
        ):
            raise ValueError("FP64 boundary with one value per fixed knot is required")
        inputs = [
            torch.as_tensor(x, dtype=boundary.dtype, device=boundary.device)
            for x in (initial, drift, sigma)
        ]
        b0, initial, drift, sigma = torch.broadcast_tensors(boundary[..., 0], *inputs)
        if (
            not torch.isfinite(boundary).all()
            or any(not torch.isfinite(x).all() for x in (initial, drift, sigma))
            or not torch.all(sigma > 0)
            or not torch.isfinite(initial - b0).all()
        ):
            raise ValueError("finite inputs/margins and positive sigma are required")
        return boundary + torch.zeros_like(b0)[..., None], initial, drift, sigma

    def _normalization(self, boundary, drift, sigma):
        times, grid, weights = (
            self.passage.times,
            self.passage.grid,
            self.passage.weights,
        )
        durations = times.diff()
        rates = drift[..., None] - boundary.diff(dim=-1) / durations
        if not torch.isfinite(rates).all():
            raise ArithmeticError(
                "relative drift is outside the finite arithmetic domain"
            )
        a, h = rates[..., 0], durations[0]
        samples = [
            _affine_survival_slope(a[..., None], sigma[..., None], self.local_times[0])
        ]
        final_slope = _affine_survival_slope(a, sigma, h)
        jumps = []
        if len(durations) > 1:
            scale = _diffusion_scale(grid, a[..., None], sigma[..., None], h)
            z = (grid - a[..., None] * h) / scale
            density = 2 * grid / scale.square() * torch.exp(-0.5 * z.square())
            density = density / (math.sqrt(2 * math.pi) * scale)
            for index in range(1, len(durations)):
                mass = density * weights
                denominator = final_slope.abs().clamp_min(
                    torch.finfo(torch.float64).tiny
                )
                jump = (mass.sum(dim=-1) - final_slope).abs() / denominator
                if not torch.isfinite(jump).all() or torch.any(
                    jump > self.mass_tolerance
                ):
                    raise ArithmeticError(
                        "entry flux mass is unresolved; refine space or cutoff"
                    )
                jumps.append(jump)
                a, h = rates[..., index], durations[index]
                survival = hit_and_survival(
                    grid[:, None],
                    a[..., None, None],
                    sigma[..., None, None],
                    self.local_times[index],
                )[1]
                samples.append((mass[..., :, None] * survival).sum(dim=-2))
                end_survival = hit_and_survival(
                    grid, a[..., None], sigma[..., None], h
                )[1]
                final_slope = (mass * end_survival).sum(dim=-1)
                if index < len(durations) - 1:
                    transition = killed_kernel(
                        grid[:, None],
                        grid[None, :],
                        a[..., None, None],
                        sigma[..., None, None],
                        h,
                    )
                    density = torch.matmul(mass.unsqueeze(-2), transition).squeeze(-2)
        slopes = torch.cat(samples, dim=-1)
        difference = slopes - final_slope[..., None]
        bound = self.mass_tolerance * torch.maximum(slopes.amax(dim=-1), final_slope)
        if (
            not torch.isfinite(slopes).all()
            or not torch.isfinite(final_slope).all()
            or torch.any(final_slope <= 0)
            or torch.any(difference.amin(dim=-1) < -bound)
        ):
            raise ArithmeticError(
                "invalid entry survival slopes; refine the numerical regime"
            )
        c_integral = (difference * self.discounted_weights).sum(dim=-1)
        positive_integral = (slopes * self.discounted_weights).sum(dim=-1)
        b_slope = final_slope + self.discount * c_integral
        direct_b = torch.exp(-self.discount * times[-1]) * final_slope
        direct_b = direct_b + self.discount * positive_integral
        residual = (b_slope - direct_b).abs() / b_slope.abs().clamp_min(
            torch.finfo(torch.float64).tiny
        )
        if (
            not torch.isfinite(c_integral).all()
            or torch.any(c_integral <= 0)
            or not torch.isfinite(b_slope).all()
            or not torch.isfinite(residual).all()
            or torch.any(residual > self.mass_tolerance)
        ):
            raise ArithmeticError("entry time integral is inconsistent or unresolved")
        gap = self.discount * c_integral / b_slope
        if torch.any(gap < self.minimum_gap):
            raise ArithmeticError(
                "1-k is below the declared conditioning threshold; q=0 unsupported"
            )
        return TorchNormalization(
            final_slope,
            b_slope,
            c_integral,
            final_slope / b_slope,
            gap,
            residual,
            torch.stack(jumps, dim=-1).amax(dim=-1) if jumps else torch.zeros_like(gap),
            difference.amin(dim=-1),
            torch.ones_like(gap, dtype=torch.bool),
        )

    def normalization(self, boundary, drift, sigma):
        """Compute active-path normalization; every returned coefficient is differentiable."""
        boundary, _, drift, sigma = self._inputs(
            boundary, boundary[..., 0], drift, sigma
        )
        return self._normalization(boundary, drift, sigma)

    def evaluate(self, boundary, initial, drift, sigma):
        boundary, initial, drift, sigma = self._inputs(boundary, initial, drift, sigma)
        shape = initial.shape
        stopped = initial <= boundary[..., 0]
        # Multiplying finite scalars, not a potentially overflowing boundary sum,
        # keeps all-stopped outputs connected with exactly zero derivatives.
        zero = boundary[..., 0] * 0 + initial * 0 + drift * 0 + sigma * 0
        zero = zero.reshape(-1)
        indices = torch.nonzero(~stopped.reshape(-1), as_tuple=False).flatten()

        def scatter(value, fill=0.0):
            return (zero + fill).index_copy(0, indices, value).reshape(shape)

        if indices.numel() == 0:
            norm = TorchNormalization(*[zero.reshape(shape)] * 8, ~stopped)
            one = zero.reshape(shape) + 1
            return TorchSmoothRiskResult(
                one,
                one,
                one,
                norm,
                zero.reshape(shape),
                zero.reshape(shape),
                zero.reshape(shape),
            )
        live_boundary = boundary.reshape(-1, boundary.shape[-1])[indices]
        live_initial = initial.reshape(-1)[indices]
        live_drift, live_sigma = drift.reshape(-1)[indices], sigma.reshape(-1)[indices]
        norm = self._normalization(live_boundary, live_drift, live_sigma)
        f, survival, g = self.passage(
            live_boundary, live_initial, live_drift, live_sigma
        )
        value = f + norm.survival_slope * (f - g) / (self.discount * norm.c_integral)
        direct = (f - norm.k * g) / norm.one_minus_k
        residual = (value - direct).abs() / torch.maximum(
            torch.ones_like(value), value.abs()
        )
        range_residual = torch.maximum(
            torch.zeros_like(value), torch.maximum(-value, value - 1)
        )
        if (
            not torch.isfinite(value).all()
            or not torch.isfinite(residual).all()
            or torch.any(f - g < -self.mass_tolerance)
            or torch.any(residual > self.mass_tolerance)
            or torch.any(range_residual > self.mass_tolerance)
        ):
            raise ArithmeticError(
                "normalized channel failed its numerical consistency checks"
            )
        norm = TorchNormalization(
            *[
                scatter(getattr(norm, name))
                for name in TorchNormalization.__dataclass_fields__
                if name != "evaluated"
            ],
            ~stopped,
        )
        return TorchSmoothRiskResult(
            scatter(value, 1),
            scatter(f, 1),
            scatter(g, 1),
            norm,
            scatter(residual),
            scatter(range_residual),
            scatter(1 - f - survival),
        )

    def forward(self, boundary, initial, drift, sigma):
        return self.evaluate(boundary, initial, drift, sigma).value
