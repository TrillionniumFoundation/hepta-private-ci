"""Cached killed-kernel transport for an immutable fixed-diffusion profile.

The exact identity, with arbitrary fixed center c, is
 k_a(y|x) = exp[-a(x-c)/s²-a²h/(4s²)] k_0(y|x)
            exp[a(y-c)/s²-a²h/(4s²)].
Caching k_0 removes batch-by-node-by-node exponentials and their backward
intermediates. Matrix multiplication remains O(batch*nodes²) per interval.
Only boundary, initial-state and physical-drift gradients are supported.
Rebuild the module to change its fixed profile. Unsafe gauges and initial
contact use the original dense implementation of the same quadrature.
The gauge bound controls exponent range, not a uniform gradient-error bound.
Value/gradient qualification remains necessary for each numerical profile.
"""

import torch
from moving_boundary import (
    MAX_STANDARDIZED_ARGUMENT,
    MIN_DIFFUSION_SCALE,
    NUMERICAL_MASS_TOLERANCE,
)
from torch_boundary import (
    MovingBoundary,
    discounted_hit,
    hit_and_survival,
    killed_kernel,
)

GAUGE_LOG_LIMIT = 32.0


class FixedDiffusionBoundary(MovingBoundary):
    """Fixed-sigma risk layer; construction caches internal zero-drift kernels.

    Include construction costs in performance comparisons. Inputs/buffers use
    float64; device transfer is supported. Sigma/time gradients are rejected.
    """

    def __init__(self, times, sigma, *, nodes=128, cutoff=3.0, discount=0.0):
        times = torch.as_tensor(times, dtype=torch.float64, device="cpu")
        sigma = torch.as_tensor(sigma, dtype=torch.float64, device="cpu")
        if times.requires_grad or sigma.requires_grad:
            raise ValueError(
                "times and sigma are fixed profile data, not trainable inputs"
            )
        if sigma.ndim != 0 or not torch.isfinite(sigma) or sigma <= 0:
            raise ValueError("fixed sigma must be a finite positive scalar")
        super().__init__(times, nodes=nodes, cutoff=cutoff, discount=discount)
        self.register_buffer("fixed_sigma", sigma.clone())
        duration = self.times.diff()
        scale = sigma * duration.sqrt()
        if (
            sigma < MIN_DIFFUSION_SCALE
            or sigma > MAX_STANDARDIZED_ARGUMENT
            or torch.any(scale < MIN_DIFFUSION_SCALE)
            or torch.any(scale > MAX_STANDARDIZED_ARGUMENT)
        ):
            raise ArithmeticError(
                "fixed diffusion lies outside the supported binary64 arithmetic domain"
            )
        with torch.no_grad():
            kernels = [
                killed_kernel(
                    self.grid[:, None],
                    self.grid[None, :],
                    torch.zeros_like(sigma),
                    sigma,
                    h,
                )
                for h in duration[1:-1]
            ]
            cache = (
                torch.stack(kernels)
                if kernels
                else torch.empty((0, nodes, nodes), dtype=torch.float64)
            )
        if not torch.isfinite(cache).all():
            raise ArithmeticError(
                "fixed zero-drift kernel is not representable in binary64"
            )
        self.register_buffer("zero_drift_kernels", cache)
        # Nonpersistent snapshots follow device transfer but not state loading.
        for name in ("times", "grid", "weights", "fixed_sigma"):
            self.register_buffer(
                "_profile_" + name, getattr(self, name).clone(), persistent=False
            )

    def forward(self, boundary, initial, drift):
        if boundary.ndim < 1 or boundary.shape[-1] != self.times.numel():
            raise ValueError("one boundary value is required per time knot")
        if (
            boundary.dtype != torch.float64
            or self.grid.dtype != torch.float64
            or boundary.device != self.grid.device
        ):
            raise ValueError(
                "fixed-profile inputs and buffers must share float64 dtype/device"
            )
        if self.zero_drift_kernels.requires_grad or any(
            getattr(self, name).requires_grad
            or not torch.equal(getattr(self, name), getattr(self, "_profile_" + name))
            for name in ("times", "grid", "weights", "fixed_sigma")
        ):
            raise ValueError(
                "fixed profile changed; construct a matching new cached module"
            )
        initial = torch.as_tensor(initial, dtype=boundary.dtype, device=boundary.device)
        drift = torch.as_tensor(drift, dtype=boundary.dtype, device=boundary.device)
        b0, initial, drift = torch.broadcast_tensors(boundary[..., 0], initial, drift)
        if not all(torch.isfinite(value).all() for value in (boundary, initial, drift)):
            raise ValueError("finite boundary, initial value and drift are required")
        boundary = boundary + torch.zeros_like(b0)[..., None]
        x = initial - b0
        if torch.any(x <= 0):
            return super().forward(boundary, initial, drift, self.fixed_sigma)
        duration = self.times.diff()
        relative_drift = drift[..., None] - boundary.diff(dim=-1) / duration
        sigma = self.fixed_sigma
        variance_rate = sigma.square()
        center = (self.grid[0] + self.grid[-1]) / 2
        radius = (self.grid[-1] - self.grid[0]) / 2
        with torch.no_grad():
            internal = relative_drift[..., 1:-1]
            gauge_bound = (
                internal.abs() * radius / variance_rate
                + internal.square() * duration[1:-1] / (4 * variance_rate)
            )
            safe = torch.isfinite(gauge_bound).all() and torch.all(
                gauge_bound <= GAUGE_LOG_LIMIT
            )
        if not safe:
            return super().forward(boundary, initial, drift, sigma)
        hit, survival = hit_and_survival(x, relative_drift[..., 0], sigma, duration[0])
        discounted = (
            hit
            if self.discount == 0
            else discounted_hit(
                x, relative_drift[..., 0], sigma, duration[0], self.discount
            )
        )
        if len(duration) > 1:
            density = killed_kernel(
                x[..., None],
                self.grid,
                relative_drift[..., 0, None],
                sigma,
                duration[0],
            )
            for step in range(1, len(duration)):
                rate = relative_drift[..., step, None]
                local_hit, local_survival = hit_and_survival(
                    self.grid, rate, sigma, duration[step]
                )
                mass = density * self.weights
                hit = hit + (mass * local_hit).sum(dim=-1)
                local_discounted = (
                    local_hit
                    if self.discount == 0
                    else discounted_hit(
                        self.grid, rate, sigma, duration[step], self.discount
                    )
                )
                discounted = discounted + torch.exp(
                    -self.discount * self.times[step]
                ) * (mass * local_discounted).sum(dim=-1)
                if step == len(duration) - 1:
                    survival = (mass * local_survival).sum(dim=-1)
                else:
                    gauge = rate * (self.grid - center) / variance_rate
                    half_decay = rate.square() * duration[step] / (4 * variance_rate)
                    weighted = mass * torch.exp(-gauge - half_decay)
                    density = torch.matmul(weighted, self.zero_drift_kernels[step - 1])
                    density = density * torch.exp(gauge - half_decay)
        missing = 1 - hit - survival
        internal_times = self.times[1:-1]
        means = (
            initial[..., None] + drift[..., None] * internal_times - boundary[..., 1:-1]
        )
        tail = torch.special.ndtr(
            (means - self.cutoff) / (sigma * internal_times.sqrt())
        ).sum(dim=-1)
        if (
            not all(
                torch.isfinite(value).all() for value in (hit, survival, discounted)
            )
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
