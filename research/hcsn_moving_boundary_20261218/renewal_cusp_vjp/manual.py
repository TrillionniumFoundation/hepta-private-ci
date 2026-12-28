"""First-order adjoint of the accepted, fixed-grid cusp-corrected map."""

import math
from dataclasses import dataclass

import numpy as np
from renewal_cusp.cusp import _weight_plan
from renewal_transport import renewal_transport
from renewal_vjp.manual import RenewalProfile

from .cohort import cohort_vjp

GAMMA = 2 * math.sqrt(2 / math.pi)


@dataclass(frozen=True)
class CuspTape:
    profile: RenewalProfile
    boundary: np.ndarray
    initial_margin: float
    reset_margin: float
    drift: float
    sigma: float
    intensity: np.ndarray
    reset_flux: np.ndarray
    beta: np.ndarray
    errors: np.ndarray
    count_weights: np.ndarray
    mean_count: float
    estimated_array_bytes: int

    def vjp(self, upstream=None, count_upstream=0.0):
        """Joint VJP of intensity and corrected count, with one cohort replay."""
        profile = self.profile
        n, delay = len(profile.times) - 1, profile.delay_steps
        upstream = (
            np.zeros(n + 1)
            if upstream is None
            else np.array(upstream, dtype=float, copy=True)
        )
        if upstream.shape != (n + 1,) or not np.isfinite(upstream).all():
            raise ValueError("one finite intensity adjoint per time is required")
        if np.ndim(count_upstream) != 0 or not math.isfinite(float(count_upstream)):
            raise ValueError("a finite scalar count adjoint is required")
        eta = float(count_upstream)
        bar_j = upstream + eta * self.count_weights
        beta_direct = eta * self.intensity * self.errors[::-1]
        beta_direct[[0, -1]] = 0
        bar_beta = beta_direct.copy()
        bar_initial = np.zeros(n + 1)
        bar_reset = np.zeros((n + 1, n + 1))
        for i in range(n, 0, -1):
            bar_initial[i] = bar_j[i]
            upper = i - delay
            if upper > 0:
                errors = self.errors[upper - np.arange(upper)]
                weights = profile.dt + self.beta[:upper] * errors
                flux = self.reset_flux[delay:i, i]
                bar_reset[delay:i, i] += bar_j[i] * weights * self.intensity[:upper]
                bar_beta[:upper] += bar_j[i] * self.intensity[:upper] * flux * errors
                bar_j[:upper] += bar_j[i] * weights * flux

        result = cohort_vjp(self, bar_initial, bar_reset)
        gradients = result["gradients"]
        bar_a = np.zeros(n)
        transfer = GAMMA * bar_beta[1:-1] / self.sigma
        bar_a[:-1] += transfer
        bar_a[1:] -= transfer
        beta_boundary = np.zeros(n + 1)
        beta_boundary[:-1] += bar_a / profile.dt
        beta_boundary[1:] -= bar_a / profile.dt
        beta_sigma = -float(self.beta[1:-1] @ bar_beta[1:-1]) / self.sigma
        gradients["boundary"] += beta_boundary
        gradients["sigma"] += beta_sigma
        # beta depends on adjacent drift differences; its direct mu derivative is zero.
        if not all(np.isfinite(value).all() for value in gradients.values()):
            raise ArithmeticError("cusp VJP left the finite arithmetic domain")
        return {
            "gradients": gradients,
            "beta_adjoint": bar_beta,
            "beta_direct_count_adjoint": beta_direct,
            "beta_recursive_adjoint": bar_beta - beta_direct,
            "beta_chain_boundary": beta_boundary,
            "beta_chain_sigma": beta_sigma,
            "cohort_replays": 1,
            "saved_mass_bytes": result["saved_mass_bytes"],
            "estimated_array_bytes": self.estimated_array_bytes,
            "backward_kind": "first-order finite cusp-quadrature VJP; fixed times, delay and cutoff",
        }


def evaluate(profile, boundary, initial_margin, reset_margin, drift, sigma):
    """Evaluate the frozen cusp formula on the strictly positive-weight interior."""
    if not isinstance(profile, RenewalProfile):
        raise TypeError("a fixed RenewalProfile is required")
    n = len(profile.times) - 1
    # Budget additional adjoint/tape arrays conservatively; not a process-RSS limit.
    extra_bytes = 8 * (2 * (n + 1) ** 2 + 20 * (n + 1))
    estimate = profile.estimated_array_bytes + extra_bytes
    if estimate > profile.array_budget_bytes:
        raise MemoryError(
            f"cusp array estimate {estimate} exceeds budget {profile.array_budget_bytes}"
        )
    boundary = np.array(boundary, dtype=float, copy=True)
    scalars = list(map(float, [initial_margin, reset_margin, drift, sigma]))
    _, beta, errors, count_weights, delay, minimum, _ = _weight_plan(
        profile.times, boundary, scalars[2], scalars[3], profile.refractory
    )
    if np.min(count_weights) <= 0 or (minimum is not None and minimum <= 0):
        raise ArithmeticError("VJP requires the strictly positive-weight interior")
    parent = renewal_transport(
        profile.times,
        boundary,
        *scalars,
        profile.refractory,
        nodes=profile.nodes,
        cutoff=profile.cutoff,
        mass_tolerance=profile.mass_tolerance,
    )
    initial, reset = (
        parent["initial_first_hit_density"],
        parent["reset_first_hit_density"],
    )
    intensity = np.zeros(n + 1)
    for i in range(1, n + 1):
        upper = i - delay
        weights = (
            profile.dt + beta[:upper] * errors[upper - np.arange(upper)]
            if upper > 0
            else np.empty(0)
        )
        reinjection = (
            float((intensity[:upper] * weights) @ reset[delay:i, i])
            if upper > 0
            else 0.0
        )
        intensity[i] = initial[i] + reinjection
    mean_count = float(count_weights @ intensity)
    if (
        not np.isfinite(intensity).all()
        or np.any(intensity < 0)
        or not math.isfinite(mean_count)
        or mean_count < 0
    ):
        raise ArithmeticError("cusp output left the finite nonnegative domain")
    for array in (boundary, intensity, reset, beta, errors, count_weights):
        array.setflags(write=False)
    return CuspTape(
        profile,
        boundary,
        *scalars,
        intensity,
        reset,
        beta,
        errors,
        count_weights,
        mean_count,
        estimate,
    )
