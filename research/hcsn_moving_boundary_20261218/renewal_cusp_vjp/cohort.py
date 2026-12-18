"""Controlled extraction of the frozen cohort replay and reverse body.

Origin: renewal_vjp/manual.py at source commit
203ecfe8ef6db7d846639f943c28e548127fd867, SHA256
7d0083e0c006f39e07b3de5ffa3cb8ab1389030de51850ccca02d52a999e5c1d.
Only the physical-state name changes from self to state in the extracted body.
verify_extraction.py checks normalized AST equality. This is a new helper;
its new callers require their own qualification and do not inherit old results.
"""

import numpy as np

from moving_boundary import killed_kernel
from renewal_transport import affine_hit_density
from renewal_vjp.manual import _flux_partials, _kernel_partials


def cohort_vjp(state, bar_initial_flux, bar_reset_flux):
    """One replay and reverse, for supplied adjoints of the cohort flux tables."""
    profile = state.profile
    n, m = len(profile.times) - 1, profile.nodes
    if (np.shape(bar_initial_flux) != (n + 1,)
            or np.shape(bar_reset_flux) != (n + 1, n + 1)
            or not np.isfinite(bar_initial_flux).all()
            or not np.isfinite(bar_reset_flux).all()):
        raise ValueError("finite adjoints matching the cohort flux tables required")
    a = state.drift - np.diff(state.boundary) / profile.dt
    # The normalized-AST comparison starts at this density assignment.
    density = np.zeros((n + 1, m))
    masses = [None] * n
    for i in range(n):
        if i > 0:
            masses[i] = density[: i + 1] * profile.weights
        if i == n - 1:
            break
        if i == 0:
            distances = np.array([state.initial_margin, state.reset_margin])
            density[:2] = killed_kernel(
                distances[:, None], profile.grid, a[i], state.sigma, profile.dt
            )
        else:
            kernel = killed_kernel(
                profile.grid[:, None],
                profile.grid[None, :],
                a[i],
                state.sigma,
                profile.dt,
            )
            density[: i + 1] = masses[i] @ kernel
            density[i + 1] = killed_kernel(
                state.reset_margin, profile.grid, a[i], state.sigma, profile.dt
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
            distances = np.array([state.initial_margin, state.reset_margin])
            da, ds, dx = _flux_partials(distances, a[i], state.sigma, profile.dt)
            bar_a[i] += float(lam @ da)
            bar_sigma += float(lam @ ds)
            bar_x0 += float(lam[0] * dx[0])
            bar_xr += float(lam[1] * dx[1])
            if bar_density is not None:
                _, da, ds, dx = _kernel_partials(
                    distances[:, None], profile.grid, a[i], state.sigma, profile.dt
                )
                bar_a[i] += float(np.sum(bar_density * da))
                bar_sigma += float(np.sum(bar_density * ds))
                dx_rows = np.sum(bar_density * dx, axis=1)
                bar_x0 += float(dx_rows[0])
                bar_xr += float(dx_rows[1])
            break
        mass = masses[i]
        local_flux = affine_hit_density(profile.grid, a[i], state.sigma, profile.dt)
        bar_mass = lam[:-1, None] * local_flux
        bar_flux = lam[:-1] @ mass
        da, ds, _ = _flux_partials(profile.grid, a[i], state.sigma, profile.dt)
        bar_a[i] += float(bar_flux @ da)
        bar_sigma += float(bar_flux @ ds)
        da, ds, dx = _flux_partials(state.reset_margin, a[i], state.sigma, profile.dt)
        bar_a[i] += float(lam[-1] * da)
        bar_sigma += float(lam[-1] * ds)
        bar_xr += float(lam[-1] * dx)
        if bar_density is not None:
            kernel, da, ds, _ = _kernel_partials(
                profile.grid[:, None],
                profile.grid[None, :],
                a[i],
                state.sigma,
                profile.dt,
            )
            bar_mass += bar_density[:-1] @ kernel.T
            bar_kernel = mass.T @ bar_density[:-1]
            bar_a[i] += float(np.sum(bar_kernel * da))
            bar_sigma += float(np.sum(bar_kernel * ds))
            _, da, ds, dx = _kernel_partials(
                state.reset_margin, profile.grid, a[i], state.sigma, profile.dt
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
