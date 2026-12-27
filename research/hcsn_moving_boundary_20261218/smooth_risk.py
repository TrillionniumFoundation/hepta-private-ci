"""C1 normalized stopping-risk channel for a fixed deterministic log boundary.

The exact-model TP2 proof is separate from these guarded numerical quadratures.
This prototype supports q>0 with a declared normalization gap, not q=0, an
endogenous random boundary, or a particular feasible financial debt contract.
"""

from dataclasses import dataclass
import math

import numpy as np
from scipy.special import ndtr

from moving_boundary import (
    first_passage,
    hit_and_survival,
    killed_kernel,
    quadrature_grid,
)


def _affine_survival_slope(drift, sigma, duration):
    """Right initial-distance derivative of constant-drift survival at zero."""
    z = drift * np.sqrt(duration) / sigma
    large_negative = z < -12
    v = np.where(large_negative, -z, 12.0)
    inverse_square = v**-2
    coefficients, coefficient = [], 1.0
    for order in range(1, 21):
        if order > 1:
            coefficient *= -(2 * order - 1)
        coefficients.append(coefficient)
    correction = np.zeros_like(z)
    for coefficient in reversed(coefficients):
        correction = (correction + coefficient) * inverse_square
    density = np.exp(-0.5 * z**2) / np.sqrt(2 * np.pi)
    positive_part = np.where(
        large_negative, density * correction, density + z * ndtr(z)
    )
    return 2 * positive_part / (sigma * np.sqrt(duration))


@dataclass(frozen=True)
class Normalization:
    survival_slope: float
    discounted_deficit_slope: float
    c_integral: float
    k: float
    one_minus_k: float
    positive_integral_relative_residual: float
    entry_max_relative_mass_jump: float
    minimum_sample_slope_difference: float


@dataclass(frozen=True)
class SmoothRiskResult:
    margin: float
    value: float
    first_hit_probability: float
    discounted_hit: float
    algebraic_relative_residual: float
    range_residual: float
    unallocated_mass: float
    endpoint_tail_bound: float


class SmoothRiskChannel:
    """Scalar NumPy research channel with a separately qualified normalization.

    Boundary and time grid remain fixed when margin changes. The entry flux
    is propagated with positive spatial quadrature. First-interval time uses
    t=u² to remove its integrable entrance singularity. Numerical guards are
    consistency checks; callers must also refine space, time and the cutoff.
    """

    def __init__(
        self,
        times,
        boundary,
        drift,
        sigma,
        *,
        discount,
        nodes=192,
        time_nodes=32,
        cutoff=4.0,
        mass_tolerance=1e-8,
        minimum_gap=1e-6,
    ):
        times, boundary = (
            np.asarray(times, dtype=float),
            np.asarray(boundary, dtype=float),
        )
        if (
            times.ndim != 1
            or not 2 <= len(times) <= 65
            or boundary.shape != times.shape
            or times[0] != 0
            or not np.isfinite(times).all()
            or not np.isfinite(boundary).all()
            or not np.all(np.diff(times) > 0)
        ):
            raise ValueError(
                "finite matching paths with 1..64 positive segments are required"
            )
        if (
            not np.isfinite([drift, sigma, discount, mass_tolerance, minimum_gap]).all()
            or sigma <= 0
            or discount <= 0
            or mass_tolerance <= 0
            or not 0 < minimum_gap < 1
        ):
            raise ValueError(
                "sigma, discount and mass tolerance must be positive; gap is in (0,1)"
            )
        if not isinstance(time_nodes, int) or not 8 <= time_nodes <= 128:
            raise ValueError("time_nodes must be an integer in [8,128]")
        if not isinstance(nodes, int) or not 16 <= nodes <= 512:
            raise ValueError("spatial nodes must be an integer in [16,512]")
        self.times, self.boundary = times.copy(), boundary - boundary[0]
        self.drift, self.sigma, self.discount = (
            float(drift),
            float(sigma),
            float(discount),
        )
        self.nodes, self.time_nodes, self.cutoff = nodes, time_nodes, float(cutoff)
        self.mass_tolerance, self.minimum_gap = (
            float(mass_tolerance),
            float(minimum_gap),
        )
        self.grid, self.weights = quadrature_grid(nodes, cutoff)
        duration = np.diff(times)
        self.rates = drift - np.diff(boundary) / duration
        points, weights = np.polynomial.legendre.leggauss(time_nodes)
        self.segments, sample_times, sample_weights = [], [], []
        for index, (h, a) in enumerate(zip(duration, self.rates)):
            if index == 0:
                u = (points + 1) * np.sqrt(h) / 2
                local_time, local_weight = u**2, weights * np.sqrt(h) * u
            else:
                local_time, local_weight = (points + 1) * h / 2, weights * h / 2
            local_survival = (
                hit_and_survival(self.grid[:, None], a, sigma, local_time[None, :])[1]
                if index
                else None
            )
            end_survival = (
                hit_and_survival(self.grid, a, sigma, h)[1] if index else None
            )
            transition = (
                killed_kernel(self.grid[:, None], self.grid[None, :], a, sigma, h)
                if 0 < index < len(duration) - 1
                else None
            )
            self.segments.append(
                (h, local_time, local_survival, end_survival, transition)
            )
            sample_times.append(times[index] + local_time)
            sample_weights.append(local_weight)
        self.sample_times = np.concatenate(sample_times)
        self.discounted_weights = np.concatenate(sample_weights) * np.exp(
            -discount * self.sample_times
        )
        slopes, final_slope, jumps = self._entry_slopes()
        difference = slopes - final_slope
        if (
            not np.isfinite(slopes).all()
            or not math.isfinite(final_slope)
            or final_slope <= 0
            or np.min(difference) < -mass_tolerance * max(slopes.max(), final_slope)
        ):
            raise ArithmeticError(
                "invalid entry survival slopes; refine the numerical regime"
            )
        c_integral = float(self.discounted_weights @ difference)
        positive_integral = float(self.discounted_weights @ slopes)
        b_slope = final_slope + discount * c_integral
        direct_b = (
            np.exp(-discount * times[-1]) * final_slope + discount * positive_integral
        )
        residual = abs(b_slope - direct_b) / max(abs(b_slope), np.finfo(float).tiny)
        if c_integral <= 0 or not math.isfinite(b_slope) or residual > mass_tolerance:
            raise ArithmeticError("entry time integral is inconsistent or unresolved")
        gap = discount * c_integral / b_slope
        if gap < minimum_gap:
            raise ArithmeticError(
                "1-k is below the declared conditioning threshold; q=0 is unsupported"
            )
        self.normalization = Normalization(
            float(final_slope),
            float(b_slope),
            c_integral,
            float(final_slope / b_slope),
            float(gap),
            float(residual),
            float(max(jumps, default=0.0)),
            float(difference.min()),
        )

    def _entry_slopes(self):
        h, local_time, _, _, _ = self.segments[0]
        a, sigma = self.rates[0], self.sigma
        samples = [_affine_survival_slope(a, sigma, local_time)]
        final_slope = float(_affine_survival_slope(a, sigma, h))
        density = (
            2
            * self.grid
            / (sigma**2 * h)
            * np.exp(-((self.grid - a * h) ** 2) / (2 * sigma**2 * h))
            / np.sqrt(2 * np.pi * sigma**2 * h)
        )
        jumps = []
        for h, _, local_survival, end_survival, transition in self.segments[1:]:
            mass = density * self.weights
            jump = abs(float(mass.sum()) - final_slope) / max(
                abs(final_slope), np.finfo(float).tiny
            )
            jumps.append(jump)
            if not math.isfinite(jump) or jump > self.mass_tolerance:
                raise ArithmeticError(
                    "entry flux mass is unresolved; refine space or increase cutoff"
                )
            samples.append(mass @ local_survival)
            final_slope = float(mass @ end_survival)
            if transition is not None:
                density = mass @ transition
        return np.concatenate(samples), final_slope, jumps

    def evaluate(self, margin):
        margin = float(margin)
        if not math.isfinite(margin):
            raise ValueError("margin must be finite")
        if margin <= 0:
            return SmoothRiskResult(margin, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0)
        passage = first_passage(
            self.times,
            self.boundary,
            margin,
            self.drift,
            self.sigma,
            discount=self.discount,
            nodes=self.nodes,
            cutoff=self.cutoff,
        )
        norm = self.normalization
        f, g = passage.hit_probability, passage.discounted_hit
        # q is strictly positive and its conditioning threshold is checked.
        # An adaptive/analytic L_q implementation is needed before claiming q=0 support.
        value = f + norm.survival_slope * (f - g) / (self.discount * norm.c_integral)
        direct = (f - norm.k * g) / norm.one_minus_k
        residual = abs(value - direct) / max(1.0, abs(value))
        range_residual = max(0.0, -value, value - 1.0)
        if (
            not math.isfinite(value)
            or f - g < -self.mass_tolerance
            or residual > self.mass_tolerance
            or range_residual > self.mass_tolerance
        ):
            raise ArithmeticError(
                "normalized channel failed its numerical consistency checks"
            )
        # Raw sub-tolerance residuals are retained. No probability clipping.
        return SmoothRiskResult(
            margin,
            float(value),
            f,
            g,
            float(residual),
            float(range_residual),
            passage.unallocated_mass,
            passage.endpoint_tail_bound,
        )
