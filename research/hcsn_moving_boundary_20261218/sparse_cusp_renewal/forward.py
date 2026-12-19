"""Fixed-macro cusp quadrature with normalized structural reset cohorts.

The base density uses the corrected renewal intensity. Unit cohorts are
retained at every reachable structural knot, including beta zero. This is
an exact real-arithmetic reorganization on the fixed macro-boundary family.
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
from renewal_cusp.cusp import sqrt_trapezoid_errors
from renewal_transport import affine_hit_density


@dataclass(frozen=True)
class SparseCuspProfile:
    """Fixed uniform clock and macro indices, with an independent array budget."""

    times: object
    refractory: float
    macro_indices: object
    nodes: int = 128
    cutoff: float = 4.0
    mass_tolerance: float = 1e-8
    array_budget_bytes: int = 64 * 1024 * 1024
    dt: float = field(init=False)
    delay_steps: int = field(init=False)
    macro_durations: np.ndarray = field(init=False, repr=False)
    active_macro_indices: np.ndarray = field(init=False, repr=False)
    estimated_array_bytes: int = field(init=False)
    grid: np.ndarray = field(init=False, repr=False)
    weights: np.ndarray = field(init=False, repr=False)

    def __post_init__(self):
        if any(
            getattr(value, "requires_grad", False)
            for value in (self.times, self.macro_indices)
        ):
            raise ValueError("times and macro indices are fixed configuration")
        for name in ("refractory", "cutoff", "mass_tolerance"):
            value = getattr(self, name)
            if (
                getattr(value, "requires_grad", False)
                or np.ndim(value) != 0
                or not np.isrealobj(value)
            ):
                raise ValueError("profile controls must be fixed real scalar values")
            object.__setattr__(self, name, float(value))
        if not np.isrealobj(self.times):
            raise ValueError("fixed times must be real")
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
        n, m = len(times) - 1, self.nodes
        dt = float(times[-1]) / n
        if not math.isfinite(dt) or dt <= 0:
            raise ValueError("the uniform interval must be finite and positive")
        canonical = np.arange(n + 1, dtype=np.float64) * dt
        if not np.isfinite(canonical).all() or np.max(abs(times - canonical)) > (
            64 * np.finfo(float).eps * max(1, times[-1])
        ):
            raise ValueError("a uniform time grid is required")
        ratio = self.refractory / dt
        if not math.isfinite(ratio):
            raise ValueError("the fixed refractory/grid ratio must be finite")
        delay = round(ratio)
        if (
            delay < 1
            or delay > np.iinfo(np.int64).max - n
            or abs(ratio - delay) > 1e-10
        ):
            raise ValueError("positive integer-grid delay within int64 required")
        raw_indices = np.asarray(self.macro_indices)
        if (
            raw_indices.ndim != 1
            or raw_indices.dtype.kind not in "iu"
            or not 2 <= len(raw_indices) <= n + 1
            or raw_indices[0] != 0
            or raw_indices[-1] != n
            or not np.all(raw_indices[1:] > raw_indices[:-1])
        ):
            raise ValueError(
                "strictly increasing integer macro indices from 0 to N required"
            )
        indices = np.array(raw_indices, dtype=np.int64, copy=True)
        active = np.array(
            [j for j in indices[1:-1] if int(j) + delay < n], dtype=np.int64
        )
        durations = np.diff(indices) * dt
        a = len(active)
        # Full histories plus conservative matrix/vector allowances for the VJP.
        estimate = 8 * (
            (a + 1) * (n + 1) * m
            + 16 * m * m
            + 32 * (a + 1) * m
            + 24 * (n + 1)
            + 16 * len(indices)
        )
        if estimate > self.array_budget_bytes:
            raise MemoryError(
                f"sparse cusp array estimate {estimate} exceeds budget {self.array_budget_bytes}"
            )
        grid, weights = quadrature_grid(m, self.cutoff)
        for array in (canonical, indices, active, durations, grid, weights):
            array.setflags(write=False)
        for name, value in (
            ("times", canonical),
            ("macro_indices", indices),
            ("active_macro_indices", active),
            ("macro_durations", durations),
            ("dt", dt),
            ("delay_steps", delay),
            ("estimated_array_bytes", estimate),
            ("grid", grid),
            ("weights", weights),
        ):
            object.__setattr__(self, name, value)


@dataclass(frozen=True)
class SparseCuspTape:
    """Full-window first-order tape; terminal densities are diagnostics only."""

    profile: SparseCuspProfile
    theta: np.ndarray
    boundary: np.ndarray
    initial_margin: float
    reset_margin: float
    drift: float
    sigma: float
    macro_rates: np.ndarray
    beta: np.ndarray
    E: np.ndarray
    count_weights: np.ndarray
    base_density: np.ndarray
    rho: np.ndarray
    intensity: np.ndarray
    mean_count: float
    diagnostics: dict


def evaluate(profile, theta, initial_margin, reset_margin, drift, sigma):
    """Evaluate corrected intensity/count on a fixed macro-boundary family.

    Direct macro slopes avoid invented numerical knots. The old fine-boundary
    graph can still differ by rounding. Local nonnegative unit-cohort checks
    do not reproduce the old solver's cumulative per-cohort acceptance domain.
    """
    if not isinstance(profile, SparseCuspProfile):
        raise TypeError("a SparseCuspProfile is required")
    if getattr(theta, "requires_grad", False) or not np.isrealobj(theta):
        raise ValueError("NumPy evaluation requires ordinary real theta values")
    theta = np.array(theta, dtype=np.float64, copy=True)
    if theta.shape != profile.macro_indices.shape or not np.isfinite(theta).all():
        raise ValueError("one finite theta per fixed macro index is required")
    physical = (initial_margin, reset_margin, drift, sigma)
    if any(
        getattr(value, "requires_grad", False)
        or np.ndim(value) != 0
        or not np.isrealobj(value)
        for value in physical
    ):
        raise ValueError("finite real scalar physical parameters are required")
    initial_margin, reset_margin, drift, sigma = map(float, physical)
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
    grid, weights, dt = profile.grid, profile.weights, profile.dt
    structural = profile.macro_indices[1:-1]
    active = profile.active_macro_indices
    releases = active + profile.delay_steps
    with np.errstate(over="raise", divide="raise", invalid="raise"):
        macro_rates = drift - np.diff(theta) / profile.macro_durations
        boundary = np.interp(np.arange(n + 1), profile.macro_indices, theta)
        beta = np.zeros(n + 1)
        beta[structural] = (
            2 * math.sqrt(2 / math.pi) * (macro_rates[:-1] - macro_rates[1:]) / sigma
        )
        errors = sqrt_trapezoid_errors(n, dt)
        count_weights = dt + beta * errors[::-1]
        count_weights[[0, -1]] = dt / 2
        reinjection_minima = dt + np.minimum(beta[active], 0) * errors[n - releases]
    if not all(
        np.isfinite(array).all()
        for array in (
            macro_rates,
            boundary,
            beta,
            errors,
            count_weights,
            reinjection_minima,
        )
    ):
        raise ArithmeticError("sparse cusp weights or macro rates are not finite")
    if np.any(count_weights <= 0):
        raise ArithmeticError("sparse cusp count weights must be strictly positive")
    if np.any(reinjection_minima <= 0):
        raise ArithmeticError(
            "sparse cusp reinjection weights must be strictly positive"
        )
    base = np.zeros((n + 1, m))
    rho = np.zeros((len(active), n + 1, m))
    intensity = np.zeros(n + 1)
    maximum_partition = 0.0
    minimum_defect, maximum_defect = math.inf, -math.inf
    maximum_tail = 0.0
    maximum_correction = 0.0
    for index in range(n):
        slot = int(np.searchsorted(profile.macro_indices, index, side="right") - 1)
        rate = macro_rates[slot]
        masses = np.vstack((base[index], rho[:, index])) * weights
        flux_grid = affine_hit_density(grid, rate, sigma, dt)
        fluxes = masses @ flux_grid
        next_rows = np.zeros_like(masses)
        if np.any(masses):
            kernel = killed_kernel(grid[:, None], grid[None, :], rate, sigma, dt)
            next_rows = masses @ kernel
            del kernel
        atom_masses = np.zeros(len(active) + 1)
        atom_positions = np.full(len(active) + 1, reset_margin)
        if index == 0:
            atom_masses[0], atom_positions[0] = 1.0, initial_margin
        elif index >= profile.delay_steps:
            atom_masses[0] = dt * intensity[index - profile.delay_steps]
        birth = np.flatnonzero(releases == index)
        atom_masses[birth + 1] = 1.0
        atom_rows = np.flatnonzero(atom_masses)
        if atom_rows.size:
            atom_points = atom_positions[atom_rows]
            atom_kernel = killed_kernel(
                atom_points[:, None], grid[None, :], rate, sigma, dt
            )
            next_rows[atom_rows] += atom_masses[atom_rows, None] * atom_kernel
            fluxes[atom_rows] += atom_masses[atom_rows] * affine_hit_density(
                atom_points, rate, sigma, dt
            )
        base[index + 1], rho[:, index + 1] = next_rows[0], next_rows[1:]
        ready = np.flatnonzero(releases <= index)
        correction = float(
            (
                beta[active[ready]]
                * intensity[active[ready]]
                * errors[index + 1 - releases[ready]]
            )
            @ fluxes[ready + 1]
        )
        intensity[index + 1] = fluxes[0] + correction
        maximum_correction = max(maximum_correction, abs(correction))
        if (
            not np.isfinite(next_rows).all()
            or np.any(next_rows < 0)
            or not np.isfinite(fluxes).all()
            or np.any(fluxes < 0)
            or not math.isfinite(float(intensity[index + 1]))
            or intensity[index + 1] < 0
        ):
            raise ArithmeticError(
                "sparse cusp transport left the finite nonnegative domain"
            )

        hit_grid, survival_grid = hit_and_survival(grid, rate, sigma, dt)
        hits, survivals = masses @ hit_grid, masses @ survival_grid
        scale = sigma * math.sqrt(dt)
        tails = masses @ ndtr((grid + rate * dt - profile.cutoff) / scale)
        if atom_rows.size:
            atom_hit, atom_survival = hit_and_survival(
                atom_positions[atom_rows], rate, sigma, dt
            )
            hits[atom_rows] += atom_masses[atom_rows] * atom_hit
            survivals[atom_rows] += atom_masses[atom_rows] * atom_survival
            tails[atom_rows] += atom_masses[atom_rows] * ndtr(
                (atom_positions[atom_rows] + rate * dt - profile.cutoff) / scale
            )
        incoming = masses.sum(axis=1) + atom_masses
        grid_masses = next_rows @ weights
        partitions = incoming - hits - survivals
        defects = survivals - grid_masses
        allowances = profile.mass_tolerance * np.maximum(1.0, incoming)
        if (
            not all(
                np.isfinite(array).all()
                for array in (
                    incoming,
                    hits,
                    survivals,
                    grid_masses,
                    partitions,
                    defects,
                    tails,
                )
            )
            or any(
                np.any(array < 0)
                for array in (incoming, hits, survivals, grid_masses, tails)
            )
            or np.any(abs(partitions) > allowances)
            or np.any(defects < -allowances)
            or np.any(defects > tails + allowances)
        ):
            raise ArithmeticError(
                "sparse cusp local spatial mass is unresolved; refine nodes or cutoff"
            )
        maximum_partition = max(maximum_partition, float(np.max(abs(partitions))))
        minimum_defect = min(minimum_defect, float(defects.min()))
        maximum_defect = max(maximum_defect, float(defects.max()))
        maximum_tail = max(maximum_tail, float(tails.max()))
    mean_count = float(count_weights @ intensity)
    if not math.isfinite(mean_count) or mean_count < 0:
        raise ArithmeticError("sparse cusp count left the finite nonnegative domain")
    arrays = (
        profile.times,
        profile.macro_indices,
        active,
        profile.macro_durations,
        grid,
        weights,
        theta,
        boundary,
        macro_rates,
        beta,
        errors,
        count_weights,
        base,
        rho,
        intensity,
    )
    retained_bytes = sum(array.nbytes for array in arrays)
    if retained_bytes > profile.estimated_array_bytes:
        raise MemoryError("sparse cusp retained arrays exceed the declared estimate")
    for array in arrays:
        array.setflags(write=False)
    diagnostics = {
        "normalized_cohorts": len(active),
        "saved_density_bytes": base.nbytes + rho.nbytes,
        "retained_array_bytes": retained_bytes,
        "estimated_array_bytes": profile.estimated_array_bytes,
        "minimum_count_weight": float(count_weights.min()),
        "minimum_reinjection_weight": min(dt, float(reinjection_minima.min()))
        if len(active)
        else dt,
        "maximum_absolute_signed_flux_correction": maximum_correction,
        "maximum_local_partition_error": maximum_partition,
        "minimum_local_quadrature_defect": minimum_defect,
        "maximum_local_quadrature_defect": maximum_defect,
        "maximum_local_free_endpoint_tail_bound": maximum_tail,
        "terminal_base_grid_mass": float(base[-1] @ weights),
        "terminal_mass_interpretation": "Base and unit-cohort masses are diagnostics, not the old active_mass or a global probability identity.",
        "rejection_scope": "Strict weight positivity and local normalized-cohort checks; not the old cumulative per-cohort guards.",
        "budget_scope": "Named arrays and conservative workspaces; not process RSS or library caches.",
        "floating_point_scope": "Direct macro slopes versus old interpolated fine differences can differ by rounding.",
    }
    return SparseCuspTape(
        profile,
        theta,
        boundary,
        initial_margin,
        reset_margin,
        drift,
        sigma,
        macro_rates,
        beta,
        errors,
        count_weights,
        base,
        rho,
        intensity,
        mean_count,
        diagnostics,
    )
