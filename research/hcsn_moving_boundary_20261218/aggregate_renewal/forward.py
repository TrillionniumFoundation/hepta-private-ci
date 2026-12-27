"""Linear aggregate transport for the original uncorrected renewal map.

The stored density excludes an atom released exactly at that grid time.
Such atoms enter the next step separately. Segment functions are shared with
the old implementation; its per-cohort probability guards are not inherited.
"""

import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.special import ndtr

RESEARCH = Path(__file__).resolve().parent.parent
if str(RESEARCH) not in sys.path:
    sys.path.insert(0, str(RESEARCH))

from moving_boundary import hit_and_survival, killed_kernel, quadrature_grid
from renewal_transport import affine_hit_density


@dataclass(frozen=True)
class AggregateProfile:
    """Fixed clock with a separate O(NM + M²) named-array budget.

    This estimate is not a process-RSS or library-cache bound. The old
    cohort profile and its independent budget remain unchanged.
    """

    times: object
    refractory: float
    nodes: int = 128
    cutoff: float = 4.0
    mass_tolerance: float = 1e-8
    array_budget_bytes: int = 64 * 1024 * 1024
    dt: float = field(init=False)
    delay_steps: int = field(init=False)
    estimated_array_bytes: int = field(init=False)
    grid: np.ndarray = field(init=False, repr=False)
    weights: np.ndarray = field(init=False, repr=False)

    def __post_init__(self):
        if getattr(self.times, "requires_grad", False):
            raise ValueError("times are fixed configuration")
        for name in ("refractory", "cutoff", "mass_tolerance"):
            value = getattr(self, name)
            if getattr(value, "requires_grad", False) or np.ndim(value) != 0:
                raise ValueError("profile controls must be fixed scalar values")
            object.__setattr__(self, name, float(value))
        times = np.array(self.times, dtype=np.float64, copy=True)
        if (
            times.ndim != 1
            or not 2 <= len(times) <= 1025
            or times[0] != 0
            or not np.isfinite(times).all()
            or not np.all(np.diff(times) > 0)
        ):
            raise ValueError("finite increasing fixed times starting at zero required")
        if (
            type(self.nodes) is not int
            or not 16 <= self.nodes <= 1024
            or type(self.array_budget_bytes) is not int
            or self.array_budget_bytes <= 0
            or not all(
                math.isfinite(value) and value > 0
                for value in (self.refractory, self.cutoff, self.mass_tolerance)
            )
        ):
            raise ValueError(
                "positive fixed profile and explicit array budget required"
            )
        steps = len(times) - 1
        dt = float(times[-1]) / steps
        if not math.isfinite(dt) or dt <= 0:
            raise ValueError("the uniform interval must be finite and positive")
        canonical = np.arange(steps + 1, dtype=np.float64) * dt
        if np.max(abs(times - canonical)) > 64 * np.finfo(float).eps * max(
            1, times[-1]
        ):
            raise ValueError("a uniform time grid is required")
        ratio = self.refractory / dt
        if not math.isfinite(ratio):
            raise ValueError("the fixed refractory/grid ratio must be finite")
        delay_steps = round(ratio)
        if delay_steps < 1 or abs(ratio - delay_steps) > 1e-10:
            raise ValueError("refractory delay must be a positive integer of intervals")
        n, m = steps, self.nodes
        # One (N+1,M) tape plus conservative local matrix/vector allowances.
        estimate = 8 * ((n + 1) * m + 16 * m * m + 32 * m + 16 * (n + 1))
        if estimate > self.array_budget_bytes:
            raise MemoryError(
                f"aggregate array estimate {estimate} exceeds budget {self.array_budget_bytes}"
            )
        grid, weights = quadrature_grid(self.nodes, self.cutoff)
        for array in (canonical, grid, weights):
            array.setflags(write=False)
        object.__setattr__(self, "times", canonical)
        object.__setattr__(self, "dt", dt)
        object.__setattr__(self, "delay_steps", delay_steps)
        object.__setattr__(self, "estimated_array_bytes", estimate)
        object.__setattr__(self, "grid", grid)
        object.__setattr__(self, "weights", weights)


@dataclass(frozen=True)
class AggregateTape:
    """Full-window aggregate states for a later independent first-order VJP."""

    profile: AggregateProfile
    boundary: np.ndarray
    initial_margin: float
    reset_margin: float
    drift: float
    sigma: float
    density: np.ndarray
    intensity: np.ndarray
    mean_count: float
    diagnostics: dict


def evaluate(profile, boundary, initial_margin, reset_margin, drift, sigma):
    """Evaluate J and its trapezoid count with O(NM + M²) named arrays.

    Parity is with the old uncorrected quadrature on the common accepted
    domain, up to floating-point summation order. Local aggregate guards do
    not reproduce the old per-cohort rejection or mass diagnostics.
    """
    if not isinstance(profile, AggregateProfile):
        raise TypeError("an AggregateProfile is required")
    if getattr(boundary, "requires_grad", False):
        raise ValueError("NumPy evaluation requires ordinary physical input values")
    boundary = np.array(boundary, dtype=np.float64, copy=True)
    if boundary.shape != profile.times.shape or not np.isfinite(boundary).all():
        raise ValueError("one finite boundary value per fixed time is required")
    values = (initial_margin, reset_margin, drift, sigma)
    if any(
        getattr(value, "requires_grad", False) or np.ndim(value) != 0
        for value in values
    ):
        raise ValueError("finite real scalar physical parameters are required")
    initial_margin, reset_margin, drift, sigma = map(float, values)
    if (
        not all(
            math.isfinite(value)
            for value in (initial_margin, reset_margin, drift, sigma)
        )
        or min(initial_margin, reset_margin, sigma) <= 0
    ):
        raise ValueError(
            "finite parameters and positive margins and diffusion required"
        )
    n, m = len(profile.times) - 1, profile.nodes
    rates = drift - np.diff(boundary) / profile.dt
    if not np.isfinite(rates).all():
        raise ValueError("all relative drift rates must be finite")
    density = np.zeros((n + 1, m), dtype=np.float64)
    intensity = np.zeros(n + 1, dtype=np.float64)
    grid, weights, dt = profile.grid, profile.weights, profile.dt
    maximum_partition_error = 0.0
    maximum_quadrature_defect = -math.inf
    maximum_local_tail_bound = 0.0
    minimum_quadrature_defect = math.inf
    for index, rate in enumerate(rates):
        mass = density[index] * weights
        released = (
            dt * intensity[index - profile.delay_steps]
            if index >= profile.delay_steps
            else 0.0
        )
        flux_grid = affine_hit_density(grid, rate, sigma, dt)
        flux_reset = float(affine_hit_density(reset_margin, rate, sigma, dt))
        initial = index == 0
        flux_initial = (
            float(affine_hit_density(initial_margin, rate, sigma, dt))
            if initial
            else 0.0
        )
        intensity[index + 1] = float(
            mass @ flux_grid + released * flux_reset + flux_initial
        )
        if initial:
            density[index + 1] = killed_kernel(initial_margin, grid, rate, sigma, dt)
        else:
            kernel = killed_kernel(grid[:, None], grid[None, :], rate, sigma, dt)
            density[index + 1] = mass @ kernel
        if released != 0:
            density[index + 1] += released * killed_kernel(
                reset_margin, grid, rate, sigma, dt
            )
        if (
            not np.isfinite(density[index + 1]).all()
            or not math.isfinite(float(intensity[index + 1]))
            or np.any(density[index + 1] < 0)
            or intensity[index + 1] < 0
        ):
            raise ArithmeticError(
                "aggregate transport left the finite nonnegative domain"
            )

        hit_grid, survival_grid = hit_and_survival(grid, rate, sigma, dt)
        hit_reset, survival_reset = hit_and_survival(reset_margin, rate, sigma, dt)
        hit_initial, survival_initial = (
            hit_and_survival(initial_margin, rate, sigma, dt) if initial else (0.0, 0.0)
        )
        incoming_mass = float(mass.sum() + released + float(initial))
        analytic_hit = float(mass @ hit_grid + released * hit_reset + hit_initial)
        analytic_survival = float(
            mass @ survival_grid + released * survival_reset + survival_initial
        )
        grid_mass = float(density[index + 1] @ weights)
        partition_error = incoming_mass - analytic_hit - analytic_survival
        quadrature_defect = analytic_survival - grid_mass
        scale = sigma * math.sqrt(dt)
        local_tail = float(mass @ ndtr((grid + rate * dt - profile.cutoff) / scale))
        local_tail += released * float(
            ndtr((reset_margin + rate * dt - profile.cutoff) / scale)
        )
        if initial:
            local_tail += float(
                ndtr((initial_margin + rate * dt - profile.cutoff) / scale)
            )
        allowance = profile.mass_tolerance * max(1.0, incoming_mass)
        if (
            not all(
                math.isfinite(value)
                for value in (
                    incoming_mass,
                    analytic_hit,
                    analytic_survival,
                    grid_mass,
                    partition_error,
                    quadrature_defect,
                    local_tail,
                )
            )
            or min(
                incoming_mass, analytic_hit, analytic_survival, grid_mass, local_tail
            )
            < 0
            or abs(partition_error) > allowance
            or quadrature_defect < -allowance
            or quadrature_defect > local_tail + allowance
        ):
            raise ArithmeticError(
                "aggregate local spatial mass is unresolved; refine nodes or cutoff"
            )
        maximum_partition_error = max(maximum_partition_error, abs(partition_error))
        maximum_quadrature_defect = max(maximum_quadrature_defect, quadrature_defect)
        minimum_quadrature_defect = min(minimum_quadrature_defect, quadrature_defect)
        maximum_local_tail_bound = max(maximum_local_tail_bound, local_tail)
    mean_count = float(np.trapezoid(intensity, profile.times))
    if not math.isfinite(mean_count) or mean_count < 0:
        raise ArithmeticError("aggregate mean count left the finite nonnegative domain")
    retained_bytes = sum(
        array.nbytes
        for array in (profile.times, grid, weights, boundary, density, intensity)
    )
    if retained_bytes > profile.estimated_array_bytes:
        raise MemoryError("aggregate retained arrays exceed the declared estimate")
    for array in (boundary, density, intensity):
        array.setflags(write=False)
    diagnostics = {
        "saved_density_bytes": density.nbytes,
        "retained_array_bytes": retained_bytes,
        "estimated_array_bytes": profile.estimated_array_bytes,
        "maximum_local_partition_error": maximum_partition_error,
        "minimum_local_quadrature_defect": minimum_quadrature_defect,
        "maximum_local_quadrature_defect": maximum_quadrature_defect,
        "maximum_local_free_endpoint_tail_bound": maximum_local_tail_bound,
        "terminal_grid_mass": float(density[-1] @ weights),
        "terminal_mass_interpretation": "Discrete aggregate grid mass, not the old active_mass or a global conservation certificate.",
        "rejection_scope": "Local aggregate checks differ from the old per-cohort guards.",
        "budget_scope": "Named array estimate for one full-window tape and matrix/vector workspaces; not process RSS or library caches.",
    }
    return AggregateTape(
        profile,
        boundary,
        initial_margin,
        reset_margin,
        drift,
        sigma,
        density,
        intensity,
        mean_count,
        diagnostics,
    )
