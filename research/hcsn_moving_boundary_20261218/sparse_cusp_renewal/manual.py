"""First-order adjoint for fixed-macro normalized-cohort cusp quadrature.

Only J and corrected count accept upstream derivatives. Structural unit
cohorts remain present at beta zero. This new finite map requires its own
numerical qualification.
"""

import math

import numpy as np
from aggregate_renewal.manual import _atom_vjp
from moving_boundary import killed_kernel
from renewal_transport import affine_hit_density
from renewal_vjp.manual import _flux_partials, _kernel_partials

from .forward import SparseCuspTape


def vjp(tape, upstream=None, count_upstream=0.0):
    if not isinstance(tape, SparseCuspTape):
        raise TypeError("an accepted SparseCuspTape is required")
    profile = tape.profile
    n, m = len(profile.times) - 1, profile.nodes
    upstream = (
        np.zeros(n + 1)
        if upstream is None
        else np.array(upstream, dtype=np.float64, copy=True)
    )
    if upstream.shape != (n + 1,) or not np.isfinite(upstream).all():
        raise ValueError("one finite intensity adjoint per fixed time is required")
    if np.ndim(count_upstream) != 0 or not math.isfinite(float(count_upstream)):
        raise ValueError("a finite scalar count adjoint is required")
    eta = float(count_upstream)
    macro_indices = profile.macro_indices
    structural = macro_indices[1:-1]
    active = profile.active_macro_indices
    releases = active + profile.delay_steps
    amplitudes = tape.beta[active] * tape.intensity[active]
    bar_j = upstream + eta * tape.count_weights
    beta_direct = np.zeros(n + 1)
    beta_direct[structural] = eta * tape.intensity[structural] * tape.E[n - structural]
    beta_recursive = np.zeros(n + 1)
    alpha = np.zeros(len(active))
    bar_base = np.zeros(m)
    bar_rho = np.zeros((len(active), m))
    macro_core = np.zeros(len(macro_indices) - 1)
    bar_sigma = bar_x0 = bar_xr = 0.0
    kernel_reverse_steps = 0

    for index in range(n - 1, -1, -1):
        slot = int(np.searchsorted(macro_indices, index, side="right") - 1)
        rate, lam = tape.macro_rates[slot], float(bar_j[index + 1])
        if index == 0:
            da, ds, dx = _atom_vjp(
                tape.initial_margin,
                rate,
                tape.sigma,
                profile.dt,
                profile.grid,
                lam,
                bar_base,
            )
            macro_core[slot] += da
            bar_sigma += ds
            bar_x0 += dx
            break

        existing = np.flatnonzero(releases < index)
        birth = np.flatnonzero(releases == index)
        masses = np.vstack((tape.base_density[index], tape.rho[existing, index]))
        masses *= profile.weights
        next_adjoints = np.vstack((bar_base, bar_rho[existing]))
        flux = affine_hit_density(profile.grid, rate, tape.sigma, profile.dt)
        factors = lam * tape.E[index + 1 - releases[existing]]
        # alpha differentiates amplitude; it MUST NOT be multiplied by A.
        alpha[existing] += factors * (masses[1:] @ flux)
        flux_adjoints = np.r_[lam, factors * amplitudes[existing]]
        bar_masses = flux_adjoints[:, None] * flux
        weighted_flux = flux_adjoints @ masses
        if np.any(weighted_flux):
            da, ds, _ = _flux_partials(profile.grid, rate, tape.sigma, profile.dt)
            macro_core[slot] += float(weighted_flux @ da)
            bar_sigma += float(weighted_flux @ ds)
        if np.any(next_adjoints):
            kernel, da, ds, dx = _kernel_partials(
                profile.grid[:, None],
                profile.grid[None, :],
                rate,
                tape.sigma,
                profile.dt,
            )
            bar_masses += next_adjoints @ kernel.T
            macro_core[slot] += float(np.sum((masses @ da) * next_adjoints))
            bar_sigma += float(np.sum((masses @ ds) * next_adjoints))
            kernel_reverse_steps += 1
            del kernel, da, ds, dx

        historical = index - profile.delay_steps
        atom_flux_bar, atom_density_bar = 0.0, np.zeros(m)
        if historical >= 1 or birth.size:
            reset_flux = float(
                affine_hit_density(tape.reset_margin, rate, tape.sigma, profile.dt)
            )
        if historical >= 1:
            released = profile.dt * tape.intensity[historical]
            bar_release = lam * reset_flux
            if np.any(bar_base):
                reset_kernel = killed_kernel(
                    tape.reset_margin, profile.grid, rate, tape.sigma, profile.dt
                )
                bar_release += float(bar_base @ reset_kernel)
            # Retain the history chain even if the release is numerically zero.
            bar_j[historical] += profile.dt * bar_release
            atom_flux_bar += released * lam
            atom_density_bar += released * bar_base
        if birth.size:
            row = int(birth[0])
            factor = lam * tape.E[1]
            alpha[row] += factor * reset_flux
            atom_flux_bar += factor * amplitudes[row]
            # This rho adjoint already contains future amplitude factors.
            atom_density_bar += bar_rho[row]
            j = int(active[row])
            bar_j[j] += tape.beta[j] * alpha[row]
            beta_recursive[j] += tape.intensity[j] * alpha[row]
            bar_rho[row] = 0.0

        da, ds, dx = _atom_vjp(
            tape.reset_margin,
            rate,
            tape.sigma,
            profile.dt,
            profile.grid,
            atom_flux_bar,
            atom_density_bar,
        )
        macro_core[slot] += da
        bar_sigma += ds
        bar_xr += dx
        # Use every future-state adjoint before replacing it with the prior one.
        bar_base = bar_masses[0] * profile.weights
        bar_rho[existing] = bar_masses[1:] * profile.weights

    beta_adjoint = beta_direct + beta_recursive
    gamma = 2 * math.sqrt(2 / math.pi)
    macro_beta = np.zeros_like(macro_core)
    beta_rate_adjoint = gamma * beta_adjoint[structural] / tape.sigma
    macro_beta[:-1] += beta_rate_adjoint
    macro_beta[1:] -= beta_rate_adjoint
    sigma_beta = -float(tape.beta[structural] @ beta_adjoint[structural]) / tape.sigma
    bar_sigma += sigma_beta
    durations = profile.macro_durations

    def theta_gradient(rate_adjoint):
        result = np.zeros(len(macro_indices))
        result[:-1] += rate_adjoint / durations
        result[1:] -= rate_adjoint / durations
        return result

    gradients = {
        "theta": theta_gradient(macro_core + macro_beta),
        "initial_margin": float(bar_x0),
        "reset_margin": float(bar_xr),
        # The beta contribution to common drift cancels identically.
        "drift": float(macro_core.sum()),
        "sigma": float(bar_sigma),
    }
    if not all(np.isfinite(value).all() for value in gradients.values()):
        raise ArithmeticError("sparse cusp VJP left the finite arithmetic domain")
    return {
        "gradients": gradients,
        "beta_direct_adjoint": beta_direct,
        "beta_recursive_adjoint": beta_recursive,
        "amplitude_adjoint": alpha,
        "theta_beta_chain": theta_gradient(macro_beta),
        "sigma_beta_chain": sigma_beta,
        "saved_density_bytes": tape.base_density.nbytes + tape.rho.nbytes,
        "estimated_array_bytes": profile.estimated_array_bytes,
        "normalized_cohorts": len(active),
        "kernel_reverse_steps": kernel_reverse_steps,
        "terminal_density_upstream_supported": False,
        "backward_kind": "first-order normalized-rho fixed-macro finite-quadrature VJP",
    }
