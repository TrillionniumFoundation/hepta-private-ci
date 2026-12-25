"""Fixed FP64 profiles and records for the stopping-moment risk prototype."""

import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

RESEARCH = Path(__file__).resolve().parent.parent
if str(RESEARCH) not in sys.path:
    sys.path.insert(0, str(RESEARCH))

from moving_boundary import quadrature_grid


def fixed_scalar(value, name):
    if (
        getattr(value, "requires_grad", False)
        or str(getattr(value, "device", "cpu")) != "cpu"
        or np.ndim(value) != 0
        or not np.isrealobj(value)
    ):
        raise ValueError(f"{name} must be a fixed real CPU scalar")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def phi_and_minus_one(z):
    """(1-exp(-z))/z and its small difference from one, with an exact zero."""
    z = np.asarray(z, dtype=np.float64)
    if not np.isfinite(z).all() or np.any(z < 0):
        raise ValueError("phi requires finite nonnegative fixed arguments")
    small = z <= 0.125
    safe_small = np.where(small, z, 0.0)
    difference = np.zeros_like(z)
    for order in range(10, 0, -1):
        difference = (
            difference + (-1.0) ** order / math.factorial(order + 1)
        ) * safe_small
    safe_large = np.where(small, 1.0, z)
    direct = -np.expm1(-safe_large) / safe_large - 1.0
    difference = np.where(small, difference, direct)
    return 1.0 + difference, difference


@dataclass(frozen=True)
class MomentProfile:
    times: object
    discount: object
    nodes: int = 192
    time_nodes: int = 32
    cutoff: float = 4.0
    mass_tolerance: float = 1e-8
    minimum_C_over_TA: float = 1e-8
    maximum_local_decay_r: float = 2.0
    maximum_absolute_tilt: float = 32.0
    maximum_actual_correction_fraction: float = 0.9
    durations: np.ndarray = field(init=False, repr=False)
    grid: np.ndarray = field(init=False, repr=False)
    weights: np.ndarray = field(init=False, repr=False)
    u: np.ndarray = field(init=False, repr=False)
    u_weights: np.ndarray = field(init=False, repr=False)
    local_phi: np.ndarray = field(init=False, repr=False)
    local_phi_minus_one: np.ndarray = field(init=False, repr=False)
    start_psi: np.ndarray = field(init=False, repr=False)
    start_discount: np.ndarray = field(init=False, repr=False)

    def __post_init__(self):
        if (
            getattr(self.times, "requires_grad", False)
            or str(getattr(self.times, "device", "cpu")) != "cpu"
            or not np.isrealobj(self.times)
        ):
            raise ValueError("times must be fixed real CPU configuration")
        times = np.array(self.times, dtype=np.float64, copy=True)
        if (
            times.ndim != 1
            or not 2 <= len(times) <= 65
            or times[0] != 0
            or not np.isfinite(times).all()
            or np.any(np.diff(times) <= 0)
        ):
            raise ValueError("fixed times require 1..64 positive segments from zero")
        for name in (
            "discount",
            "cutoff",
            "mass_tolerance",
            "minimum_C_over_TA",
            "maximum_local_decay_r",
            "maximum_absolute_tilt",
            "maximum_actual_correction_fraction",
        ):
            object.__setattr__(self, name, fixed_scalar(getattr(self, name), name))
        if (
            self.discount < 0
            or min(
                self.cutoff,
                self.mass_tolerance,
                self.minimum_C_over_TA,
                self.maximum_local_decay_r,
                self.maximum_absolute_tilt,
            )
            <= 0
            or not 0 < self.maximum_actual_correction_fraction < 1
        ):
            raise ValueError(
                "nonnegative q, positive controls and correction fraction in (0,1) required"
            )
        if (
            type(self.nodes) is not int
            or not 16 <= self.nodes <= 512
            or type(self.time_nodes) is not int
            or not 8 <= self.time_nodes <= 128
        ):
            raise ValueError("spatial/time nodes must be integers in [16,512]/[8,128]")
        if not math.isfinite(self.discount * times[-1]):
            raise ArithmeticError("q*T is outside the finite arithmetic domain")
        durations = np.diff(times)
        points, time_weights = np.polynomial.legendre.leggauss(self.time_nodes)
        u = np.sqrt(durations)[:, None] * (points + 1.0) / 2.0
        u_weights = np.sqrt(durations)[:, None] * time_weights / 2.0
        phi, minus = phi_and_minus_one(self.discount * u**2)
        start_phi, _ = phi_and_minus_one(self.discount * times[:-1])
        start_psi = times[:-1] * start_phi
        start_discount = np.exp(-self.discount * times[:-1])
        grid, weights = quadrature_grid(self.nodes, self.cutoff)
        if any(
            not np.isfinite(value).all() or np.any(value <= 0)
            for value in (durations, grid, weights, u, u_weights)
        ):
            raise ArithmeticError("quadrature scales must remain finite and positive")
        for name, value in (
            ("times", times),
            ("durations", durations),
            ("grid", grid),
            ("weights", weights),
            ("u", u),
            ("u_weights", u_weights),
            ("local_phi", phi),
            ("local_phi_minus_one", minus),
            ("start_psi", start_psi),
            ("start_discount", start_discount),
        ):
            value.setflags(write=False)
            object.__setattr__(self, name, value)


@dataclass(frozen=True)
class MomentNormalization:
    """Entrance diagnostics; signed jumps mean pre-projection minus grid mass."""

    survival_slope: object
    moment_slope: object
    ratio: object
    normalized_moment: object
    first_positive_moment_slope: object
    first_hybrid_moment_slope: object
    flux_entry_derivative: object
    terminal_entry_derivative: object
    hybrid_moment_entry_derivative: object
    c_matching_defect: object
    contact_residual: object
    contact_curvature: object
    entry_signed_mass_jumps: object
    entry_relative_mass_jumps: object
    evaluated: object


@dataclass(frozen=True)
class MomentRiskResult:
    value: object
    first_hit_probability: object
    survival_probability: object
    stopping_moment: object
    normalization: MomentNormalization
    unallocated_mass: object
    endpoint_tail_bound: object
    range_residual: object
    local_diagnostics: dict
