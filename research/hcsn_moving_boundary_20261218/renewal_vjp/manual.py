"""First-order VJP of fixed-grid, fixed-delay renewal quadrature.

The forward operator is the existing guarded NumPy implementation. Backward
replays cohort densities once, retains explicitly budgeted cohort masses, and
recomputes each kernel during the reverse pass. It does not differentiate the
continuous-time limit, grid selection, refractory delay or domain rejection.
"""

from dataclasses import dataclass, field
import math
from pathlib import Path
import sys

import numpy as np

RESEARCH = Path(__file__).resolve().parent.parent
if str(RESEARCH) not in sys.path:
    sys.path.insert(0, str(RESEARCH))

from moving_boundary import killed_kernel, quadrature_grid
from renewal_transport import affine_hit_density, renewal_transport


@dataclass(frozen=True)
class RenewalProfile:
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
        if getattr(self.times, "requires_grad", False) or getattr(
            self.refractory, "requires_grad", False
        ):
            raise ValueError("times and refractory delay are fixed configuration")
        for name in ("refractory", "cutoff", "mass_tolerance"):
            value = getattr(self, name)
            if getattr(value, "requires_grad", False) or np.ndim(value) != 0:
                raise ValueError("profile controls must be fixed scalar values")
            object.__setattr__(self, name, float(value))
        times = np.array(self.times, dtype=float, copy=True)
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
                math.isfinite(x) and x > 0
                for x in [self.refractory, self.cutoff, self.mass_tolerance]
            )
        ):
            raise ValueError(
                "positive fixed profile and explicit array budget required"
            )
        steps = len(times) - 1
        dt = float(times[-1]) / steps
        canonical = np.arange(steps + 1) * dt
        if np.max(abs(times - canonical)) > 64 * np.finfo(float).eps * max(
            1, times[-1]
        ):
            raise ValueError("a uniform time grid is required")
        delay_steps = int(round(self.refractory / dt))
        if delay_steps < 1 or abs(self.refractory / dt - delay_steps) > 1e-10:
            raise ValueError(
                "refractory delay must be a positive integer of grid intervals"
            )
        # Conservative named-array estimate, not a hard process-RSS guarantee.
        n, m = steps, self.nodes
        estimate = 8 * (
            m * n * (n + 1) // 2
            + 6 * (n + 1) ** 2
            + 16 * m * m
            + 8 * (n + 1) * m
            + 16 * (n + 1)
        )
        if estimate > self.array_budget_bytes:
            raise MemoryError(
                f"estimated array workspace {estimate} exceeds budget {self.array_budget_bytes}"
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


def _kernel_partials(source, target, drift, sigma, duration):
    variance = sigma * sigma * duration
    z = target - source - drift * duration
    u = 2 * source * target / variance
    normal = np.exp(-0.5 * z * z / variance) / math.sqrt(2 * math.pi * variance)
    reflected = np.exp(-u)
    bridge = -np.expm1(-u)
    kernel = normal * bridge
    da = z / (sigma * sigma) * kernel
    ds = normal * (
        (z * z / (sigma**3 * duration) - 1 / sigma) * bridge - 2 * u / sigma * reflected
    )
    dx = normal * (z / variance * bridge + 2 * target / variance * reflected)
    return kernel, da, ds, dx


def _flux_partials(distance, drift, sigma, duration):
    flux = affine_hit_density(distance, drift, sigma, duration)
    shifted = distance + drift * duration
    da = -shifted / (sigma * sigma) * flux
    ds = (shifted**2 / (sigma**3 * duration) - 1 / sigma) * flux
    dx = (1 / distance - shifted / (sigma * sigma * duration)) * flux
    return da, ds, dx


@dataclass(frozen=True)
class RenewalTape:
    profile: RenewalProfile
    boundary: np.ndarray
    initial_margin: float
    reset_margin: float
    drift: float
    sigma: float
    intensity: np.ndarray
    reset_flux: np.ndarray

    def vjp(self, upstream):
        """VJP of the stored event-intensity vector, with one replay per call."""
        profile = self.profile
        n, m = len(profile.times) - 1, profile.nodes
        upstream = np.array(upstream, dtype=float, copy=True)
        if upstream.shape != (n + 1,) or not np.isfinite(upstream).all():
            raise ValueError("one finite upstream weight per fixed time is required")
        a = self.drift - np.diff(self.boundary) / profile.dt
        bar_j = upstream.copy()
        bar_initial_flux = np.zeros(n + 1)
        bar_reset_flux = np.zeros((n + 1, n + 1))
        for i in range(n, 0, -1):
            bar_initial_flux[i] = bar_j[i]
            upper = i - profile.delay_steps
            if upper > 0:
                bar_reset_flux[profile.delay_steps : i, i] += (
                    profile.dt * bar_j[i] * self.intensity[:upper]
                )
                bar_j[:upper] += (
                    profile.dt * bar_j[i] * self.reset_flux[profile.delay_steps : i, i]
                )

        # Reconstruct only old-cohort masses, never a Torch computation graph.
        density = np.zeros((n + 1, m))
        masses = [None] * n
        for i in range(n):
            if i > 0:
                masses[i] = density[: i + 1] * profile.weights
            if i == n - 1:
                break
            if i == 0:
                distances = np.array([self.initial_margin, self.reset_margin])
                density[:2] = killed_kernel(
                    distances[:, None], profile.grid, a[i], self.sigma, profile.dt
                )
            else:
                kernel = killed_kernel(
                    profile.grid[:, None],
                    profile.grid[None, :],
                    a[i],
                    self.sigma,
                    profile.dt,
                )
                density[: i + 1] = masses[i] @ kernel
                density[i + 1] = killed_kernel(
                    self.reset_margin, profile.grid, a[i], self.sigma, profile.dt
                )
        del density
        saved_mass_bytes = sum(mass.nbytes for mass in masses if mass is not None)
        if saved_mass_bytes > profile.estimated_array_bytes:
            raise MemoryError(
                "saved cohort masses exceeded the declared array estimate"
            )

        bar_a, bar_sigma = np.zeros(n), 0.0
        bar_x0, bar_xr = 0.0, 0.0
        bar_density = None
        for i in range(n - 1, -1, -1):
            lam = np.r_[bar_initial_flux[i + 1], bar_reset_flux[: i + 1, i + 1]]
            if i == 0:
                distances = np.array([self.initial_margin, self.reset_margin])
                da, ds, dx = _flux_partials(distances, a[i], self.sigma, profile.dt)
                bar_a[i] += float(lam @ da)
                bar_sigma += float(lam @ ds)
                bar_x0 += float(lam[0] * dx[0])
                bar_xr += float(lam[1] * dx[1])
                if bar_density is not None:
                    _, da, ds, dx = _kernel_partials(
                        distances[:, None], profile.grid, a[i], self.sigma, profile.dt
                    )
                    bar_a[i] += float(np.sum(bar_density * da))
                    bar_sigma += float(np.sum(bar_density * ds))
                    dx_rows = np.sum(bar_density * dx, axis=1)
                    bar_x0 += float(dx_rows[0])
                    bar_xr += float(dx_rows[1])
                break
            mass = masses[i]
            local_flux = affine_hit_density(profile.grid, a[i], self.sigma, profile.dt)
            bar_mass = lam[:-1, None] * local_flux
            bar_flux = lam[:-1] @ mass
            da, ds, _ = _flux_partials(profile.grid, a[i], self.sigma, profile.dt)
            bar_a[i] += float(bar_flux @ da)
            bar_sigma += float(bar_flux @ ds)
            da, ds, dx = _flux_partials(self.reset_margin, a[i], self.sigma, profile.dt)
            bar_a[i] += float(lam[-1] * da)
            bar_sigma += float(lam[-1] * ds)
            bar_xr += float(lam[-1] * dx)
            if bar_density is not None:
                kernel, da, ds, _ = _kernel_partials(
                    profile.grid[:, None],
                    profile.grid[None, :],
                    a[i],
                    self.sigma,
                    profile.dt,
                )
                bar_mass += bar_density[:-1] @ kernel.T
                bar_kernel = mass.T @ bar_density[:-1]
                bar_a[i] += float(np.sum(bar_kernel * da))
                bar_sigma += float(np.sum(bar_kernel * ds))
                _, da, ds, dx = _kernel_partials(
                    self.reset_margin, profile.grid, a[i], self.sigma, profile.dt
                )
                bar_a[i] += float(bar_density[-1] @ da)
                bar_sigma += float(bar_density[-1] @ ds)
                bar_xr += float(bar_density[-1] @ dx)
            bar_density = bar_mass * profile.weights
        boundary_gradient = np.zeros(n + 1)
        boundary_gradient[:-1] += bar_a / profile.dt
        boundary_gradient[1:] -= bar_a / profile.dt
        gradients = {
            "boundary": boundary_gradient,
            "initial_margin": bar_x0,
            "reset_margin": bar_xr,
            "drift": float(bar_a.sum()),
            "sigma": bar_sigma,
        }
        if not all(np.isfinite(value).all() for value in gradients.values()):
            raise ArithmeticError("manual VJP left the finite arithmetic domain")
        return {
            "gradients": gradients,
            "saved_mass_bytes": saved_mass_bytes,
            "estimated_array_bytes": profile.estimated_array_bytes,
            "backward_kind": "first-order finite-quadrature VJP; fixed times and refractory",
        }


def evaluate(profile, boundary, initial_margin, reset_margin, drift, sigma):
    """Evaluate the unchanged parent forward operator and retain a small tape."""
    boundary = np.array(boundary, dtype=float, copy=True)
    scalars = list(map(float, [initial_margin, reset_margin, drift, sigma]))
    result = renewal_transport(
        profile.times,
        boundary,
        *scalars,
        profile.refractory,
        nodes=profile.nodes,
        cutoff=profile.cutoff,
        mass_tolerance=profile.mass_tolerance,
    )
    intensity, reset_flux = result["event_intensity"], result["reset_first_hit_density"]
    for array in (boundary, intensity, reset_flux):
        array.setflags(write=False)
    return RenewalTape(profile, boundary, *scalars, intensity, reset_flux)
