"""First-order adjoint of the original, uncorrected aggregate renewal map.

Only intensity and its fixed trapezoidal count accept upstream derivatives.
The terminal density is a diagnostic, not a differentiable state output.
Old per-cohort rejection rules and cusp corrections are not transferred.
"""

import math

import numpy as np
from moving_boundary import killed_kernel
from renewal_transport import affine_hit_density
from renewal_vjp.manual import _flux_partials, _kernel_partials

from .forward import AggregateTape


def _atom_vjp(distance, drift, sigma, dt, grid, flux_bar, density_bar):
    """Parameter derivatives of one interior point source; skip zero adjoints."""
    result = np.zeros(3)
    if flux_bar != 0:
        result += flux_bar * np.array(_flux_partials(distance, drift, sigma, dt))
    if np.any(density_bar):
        _, da, ds, dx = _kernel_partials(distance, grid, drift, sigma, dt)
        result += np.array([density_bar @ da, density_bar @ ds, density_bar @ dx])
    return result


def vjp(tape, upstream=None, count_upstream=0.0):
    """Differentiate J/count using O(NM + M²) retained/workspace arrays.

    Inputs x0 and xr are relative margins independent of the boundary knots.
    The fixed profile, quadrature coordinates and rejection decisions have no
    derivatives. This is a new finite-quadrature VJP requiring its own panel.
    """
    if not isinstance(tape, AggregateTape):
        raise TypeError("an AggregateTape from the accepted forward is required")
    profile = tape.profile
    n, m = len(profile.times) - 1, profile.nodes
    upstream = (
        np.zeros(n + 1)
        if upstream is None
        else np.array(upstream, dtype=float, copy=True)
    )
    if upstream.shape != (n + 1,) or not np.isfinite(upstream).all():
        raise ValueError("one finite intensity adjoint per fixed time is required")
    if np.ndim(count_upstream) != 0 or not math.isfinite(float(count_upstream)):
        raise ValueError("a finite scalar count adjoint is required")
    count_weights = np.full(n + 1, profile.dt)
    count_weights[[0, -1]] *= 0.5
    bar_j = upstream + float(count_upstream) * count_weights
    bar_density = np.zeros(m)
    bar_a = np.zeros(n)
    bar_sigma = bar_x0 = bar_xr = 0.0
    rates = tape.drift - np.diff(tape.boundary) / profile.dt
    kernel_reverse_steps = 0
    for index in range(n - 1, -1, -1):
        rate, lam = rates[index], float(bar_j[index + 1])
        if index == 0:
            da, ds, dx = _atom_vjp(
                tape.initial_margin,
                rate,
                tape.sigma,
                profile.dt,
                profile.grid,
                lam,
                bar_density,
            )
            bar_a[index] += da
            bar_sigma += ds
            bar_x0 += dx
            break

        mass = tape.density[index] * profile.weights
        bar_mass = np.zeros(m)
        if lam != 0:
            flux = affine_hit_density(profile.grid, rate, tape.sigma, profile.dt)
            bar_mass += lam * flux
            if np.any(mass):
                da, ds, _ = _flux_partials(profile.grid, rate, tape.sigma, profile.dt)
                bar_a[index] += lam * float(mass @ da)
                bar_sigma += lam * float(mass @ ds)
        if np.any(bar_density):
            kernel, da, ds, dx = _kernel_partials(
                profile.grid[:, None],
                profile.grid[None, :],
                rate,
                tape.sigma,
                profile.dt,
            )
            kernel_reverse_steps += 1
            bar_mass += bar_density @ kernel.T
            if np.any(mass):
                bar_a[index] += float((mass @ da) @ bar_density)
                bar_sigma += float((mass @ ds) @ bar_density)
            # Release this segment's matrices before evaluating the next one.
            del kernel, da, ds, dx

        historical = index - profile.delay_steps
        # J[0] is fixed zero, so its zero release has no physical parameter chain.
        if historical >= 1:
            released = profile.dt * tape.intensity[historical]
            bar_released = 0.0
            if lam != 0:
                bar_released += lam * float(
                    affine_hit_density(tape.reset_margin, rate, tape.sigma, profile.dt)
                )
            if np.any(bar_density):
                reset_kernel = killed_kernel(
                    tape.reset_margin, profile.grid, rate, tape.sigma, profile.dt
                )
                bar_released += float(bar_density @ reset_kernel)
            bar_j[historical] += profile.dt * bar_released
            if released != 0:
                da, ds, dx = _atom_vjp(
                    tape.reset_margin,
                    rate,
                    tape.sigma,
                    profile.dt,
                    profile.grid,
                    released * lam,
                    released * bar_density,
                )
                bar_a[index] += da
                bar_sigma += ds
                bar_xr += dx
        bar_density = bar_mass * profile.weights

    boundary_gradient = np.zeros(n + 1)
    boundary_gradient[:-1] += bar_a / profile.dt
    boundary_gradient[1:] -= bar_a / profile.dt
    gradients = {
        "boundary": boundary_gradient,
        "initial_margin": float(bar_x0),
        "reset_margin": float(bar_xr),
        "drift": float(bar_a.sum()),
        "sigma": float(bar_sigma),
    }
    if not all(np.isfinite(value).all() for value in gradients.values()):
        raise ArithmeticError("aggregate VJP left the finite arithmetic domain")
    return {
        "gradients": gradients,
        "saved_density_bytes": tape.density.nbytes,
        "estimated_array_bytes": profile.estimated_array_bytes,
        "kernel_reverse_steps": kernel_reverse_steps,
        "additional_cohort_replays": 0,
        "terminal_density_upstream_supported": False,
        "backward_kind": "first-order original uncorrected finite-quadrature VJP",
    }
