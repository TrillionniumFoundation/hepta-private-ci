"""Physical-space quadrature, identity control and exact Brownian-bridge checks."""
import json
from math import inf, log, sqrt

import numpy as np
from numpy.polynomial.legendre import leggauss

from quantile_transport import BrownianMargin, QuantileLift


def mesh(cell, age, nodes, weights):
    upper = cell.endpoint.from_conditional_log_tail(age, cell.origin, log(1e-13))
    observed = (nodes + 1) * upper / 2
    original = np.array([cell.map(age, z, inverse=True) for z in observed])
    return observed, original, weights * upper / 2


def check(base, endpoint, seed, npaths=250000):
    times = (.22, .61, 1.04)
    a, b, c = times
    start = .24
    cell = QuantileLift(start, base, endpoint)
    nodes, weights = leggauss(108)
    y_a, u_a, wa = mesh(cell, a, nodes, weights)
    y_b, u_b, wb = mesh(cell, b, nodes, weights)
    jac_b = cell.inverse_jacobian(b, y_b, u_b)
    first_weights = wa * cell.observed_marginal(a, y_a)
    weighted_transition = base.density(b-a, u_a[:, None], u_b[None, :]) * (jac_b * wb)[None, :]
    after_second_weights = first_weights @ weighted_transition
    final_bins = [(0, .18), (.18, .46), (.46, inf)]
    direct, split_once, split_twice, conditional_gaps = [], [], [], []
    fixed_observed = .31
    fixed_original = cell.map(a, fixed_observed, inverse=True)
    condweights = base.density(b-a, fixed_original, u_b) * (jac_b * wb)
    for low, high in final_bins:
        lo, hi = cell.map(c, low, True), cell.map(c, high, True)
        direct.append(float(base.survival(c, start) / endpoint.survival(c, start)
                            * endpoint.interval_mass(c, start, low, high)))
        split_once.append(float(first_weights @ base.interval_mass(c-a, u_a, lo, hi)))
        final_cond = base.interval_mass(c-b, u_b, lo, hi)
        split_twice.append(float(after_second_weights @ final_cond))
        conditional_gaps.append(float(condweights @ final_cond - base.interval_mass(c-a, fixed_original, lo, hi)))
    one_gap = float(np.max(abs(np.array(split_once)-direct)))
    two_gap = float(np.max(abs(np.array(split_twice)-direct)))
    condition_gap = max(map(abs, conditional_gaps))
    # A genuine two-time observable. Integrate over a truncated first-time
    # interval directly instead of using a discontinuous grid indicator.
    cut = .30
    first_bounded = (nodes + 1) * cut/2
    original_bounded = np.array([cell.map(a, z, True) for z in first_bounded])
    lower, upper = cell.map(c, .18, True), cell.map(c, .46, True)
    joint = float(weights * cut / 2 @ (cell.observed_marginal(a, first_bounded)
                 * base.interval_mass(c-a, original_bounded, lower, upper)))

    # Draw exact survival over each segment conditional on the Gaussian
    # endpoint. All increments and bridge uniforms are independent.
    rng = np.random.default_rng(seed)
    z = np.full(npaths, start)
    alive = np.ones(npaths, dtype=bool)
    previous_time = 0.
    first_selected = np.zeros(npaths, dtype=bool)
    for index, age in enumerate(times):
        dt = age - previous_time
        next_z = z + base.drift*dt + base.volatility*sqrt(dt)*rng.normal(size=npaths)
        can_live = alive & (next_z > 0)
        bridge_survival = np.zeros(npaths)
        bridge_survival[can_live] = -np.expm1(-2 * z[can_live] * next_z[can_live] / (base.volatility**2 * dt))
        alive = can_live & (rng.random(npaths) < bridge_survival)
        z = next_z
        previous_time = age
        if index == 0:
            first_selected = alive & (z <= cell.map(a, cut, True))
    original_bins = [cell.map(c, cutoff, True) for cutoff in (0, .18, .46, inf)]
    bin_observed = [float(np.mean(alive & (z > lo) & (z <= hi)))
                    for lo, hi in zip(original_bins[:-1], original_bins[1:])]
    joint_mc = float(np.mean(first_selected & alive & (z > lower) & (z <= upper)))
    errors = [abs(rate - expected) / sqrt(expected*(1-expected)/npaths)
              for rate, expected in zip([*bin_observed, joint_mc], [*direct, joint])]

    boundary_slope = sqrt(base.wall_density_slope(b, start) / endpoint.wall_density_slope(b, start))
    small = 1e-5
    numerical_slope = cell.map(b, small)/small
    interior = .24
    map_value = cell.map(b, interior)
    interior_sigma = base.volatility / cell.inverse_jacobian(b, map_value, interior)
    alternate_origin = QuantileLift(.42, base, endpoint).map(b, interior)
    if max(one_gap, two_gap, condition_gap) > 1e-9 or max(errors) > 5:
        raise AssertionError("Composition or Brownian bridge accuracy failed.")
    if abs(numerical_slope/boundary_slope-1) > 1e-4:
        raise AssertionError("Boundary derivative mismatch.")
    return dict(origin=start, times=times, base_drift=base.drift, base_sigma=base.volatility,
                endpoint_drift=endpoint.drift, endpoint_sigma=endpoint.volatility,
                direct_terminal_bin_masses=direct, two_interval_masses=split_once, three_interval_masses=split_twice,
                two_interval_max_error=one_gap, three_interval_max_error=two_gap,
                conditional_ck_at_fixed_state_max_error=condition_gap,
                terminal_bin_mc=bin_observed, joint_t1_le_030_t3_in_018_046=joint,
                joint_mc=joint_mc, mc_max_normalized_error=max(errors), mc_paths=npaths, seed=seed,
                boundary_derivative=boundary_slope, boundary_fd=numerical_slope,
                transformed_interior_sigma=interior_sigma, map_for_origin_024=map_value,
                map_for_origin_042=alternate_origin)


if __name__ == "__main__":
    base = BrownianMargin(.03355, .23)
    rows = [check(base, target, seed) for target, seed in (
        (base, 12547), (BrownianMargin(-.09, .35), 12548),
        (BrownianMargin(.115, .15), 12549))]
    print(json.dumps(rows, indent=2, allow_nan=False))
