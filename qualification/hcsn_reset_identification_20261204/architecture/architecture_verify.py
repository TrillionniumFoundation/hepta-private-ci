"""Small deterministic checks of original-price architecture identities.

These are mathematical diagnostics, not a trained-network benchmark.
The read-only price dependency is the frozen reset-bridge source snapshot.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np


def run(source):
    sys.path.insert(0, str(source / "contract-edit"))
    from contract_edit import prices, smooth_contract

    cell, wall_error = smooth_contract(.6, premium=.08)
    boundary = cell.boundary
    phi = lambda z: cell.equity(float(z)) / boundary
    dphi = lambda z: cell.equity_gradient(float(z)) / boundary
    constant = cell.fixed_cash / (cell.params.rate * boundary)
    tail_coefficient = (
        -cell.params.dividend * boundary / (cell.scale * (1 - cell.neg))
        + cell.fixed_cash / (cell.scale * cell.neg)
    ) / boundary

    def remainder(z, derivative=False):
        """Exact analytic remainder phi(z)-exp(z)-constant for positive z."""
        factor = cell.neg if derivative else 1.
        return tail_coefficient * factor * math.exp(cell.neg * z) + (
            -cell.terminal * cell._passage_resolvent(z, 0, derivative)
            + (cell.recovery_value - cell.amortized)
            * cell._passage_resolvent(z, cell.q, derivative)
        ) / (cell.scale * boundary)

    shift = .4

    def spread(z, derivative=False):
        if z <= -shift:
            return 0.
        if z <= 0:
            return dphi(z + shift) if derivative else phi(z + shift)
        residual = remainder(z + shift, derivative) - math.exp(shift) * remainder(z, derivative)
        return residual if derivative else constant * (1 - math.exp(shift)) + residual

    curvature = -2 * cell.source(0) / (cell.variance * boundary)
    near_wall = [{"z": z, "phi": phi(z), "phi_prime": dphi(z),
                  "phi_over_z_squared": phi(z) / z**2,
                  "phi_prime_over_z": dphi(z) / z}
                 for z in [1e-2, 1e-3, 1e-4, 1e-5]]
    check_grid = np.linspace(.001, 4, 257)
    residual_identity_error = max(abs(phi(z) - math.exp(z) - constant - remainder(z)) for z in check_grid)
    derivative_identity_error = max(abs(dphi(z) - math.exp(z) - remainder(z, True)) for z in check_grid)
    spread_identity_error = max(abs(spread(z) - (phi(z + shift) - math.exp(shift) * phi(z)))
                                for z in np.linspace(-.5, 4, 257))
    spread_tail = [{"z": z, "direct": phi(z + shift) - math.exp(shift) * phi(z),
                   "residual_form": spread(z), "derivative_residual_form": spread(z, True)}
                  for z in [4., 8., 12., 16., 24., 32.]]
    join_eps = 1e-7
    joins = [{"z": z, "value_left": spread(z - join_eps), "value_at": spread(z),
              "value_right": spread(z + join_eps), "derivative_left": spread(z - join_eps, True),
              "derivative_at": spread(z, True), "derivative_right": spread(z + join_eps, True)}
             for z in [-shift, 0.]]

    n = 8
    projections = .3 * np.arange(n)
    thresholds = projections - .15
    features = np.array([[phi(t - beta) for beta in thresholds] for t in projections])
    singular = np.linalg.svd(features, compute_uv=False)
    target = np.array([1., -.2, .7, -.5, .9, .1, -.8, .3])
    coefficients = np.linalg.solve(features, target)
    fitted = features @ coefficients

    theta = 2 * math.pi * np.arange(4096) / 4096
    radius = .8
    margin = radius * (1 + np.cos(theta)) / 2
    old = np.array([prices(cell, x) for x in margin])
    reverse = np.array([prices(cell, radius * (1 + math.cos(-t)) / 2) for t in theta])
    alias_error = float(np.max(np.abs(old - reverse)))
    centered_singular = np.linalg.svd(old - old.mean(axis=0), compute_uv=False)
    # A two-price map of one affine scalar has an outer-product Jacobian.
    z = .4
    step = 1e-5
    price_slope = np.array([dphi(z), (prices(cell, z + step)[1] - prices(cell, z - step)[1]) / (2 * step)])
    jacobian = np.outer(price_slope, np.array([.7, -1.2]))
    jacobian_singular = np.linalg.svd(jacobian, compute_uv=False)

    center, amplitude = .4, .15
    probe_c = center + amplitude * np.cos(theta)
    probe_s = center + amplitude * np.sin(theta)
    probe = np.column_stack(([phi(z) for z in probe_c], [phi(z) for z in probe_s]))
    derivative = amplitude * np.column_stack((
        -np.sin(theta) * np.array([dphi(z) for z in probe_c]),
        np.cos(theta) * np.array([dphi(z) for z in probe_s]),
    ))
    slope_grid = np.array([dphi(z) for z in np.linspace(center - amplitude, center + amplitude, 4097)])
    # Deterministic sampled pairs; this is not an interval-arithmetic certificate.
    pairs = np.array([(i, (i + lag) % len(theta)) for i in range(0, len(theta), 17)
                      for lag in [1, 11, 97, 1009, 2048]])
    cs = np.column_stack((np.cos(theta), np.sin(theta)))
    distance_ratio = np.linalg.norm(probe[pairs[:, 0]] - probe[pairs[:, 1]], axis=1) / np.linalg.norm(
        cs[pairs[:, 0]] - cs[pairs[:, 1]], axis=1)

    checks = {
        "wall_conditions": wall_error < 1e-12,
        "c1_wall_limit": abs(near_wall[-1]["phi_prime_over_z"] / curvature - 1) < 3e-5,
        "nonzero_right_curvature": curvature > 1,
        "analytic_remainder_identity": max(residual_identity_error, derivative_identity_error) < 1e-12,
        "spread_identity_on_moderate_domain": spread_identity_error < 1e-12,
        "spread_join_continuity": max(abs(row[key] - row["derivative_at"]) for row in joins
                                      for key in ["derivative_left", "derivative_right"]) < 1e-5,
        "triangular_features": np.max(np.abs(np.triu(features, 1))) == 0 and np.min(np.diag(features)) > 0,
        "finite_sample_interpolation": np.max(np.abs(fitted - target)) < 1e-10,
        "phase_price_alias": alias_error < 1e-13,
        "jacobian_rank_one_but_feature_rank_two": jacobian_singular[1] < 1e-14 and centered_singular[1] > 1e-3,
        "price_probe_no_sampled_tangent_collapse": np.min(np.linalg.norm(derivative, axis=1)) >= amplitude * slope_grid.min() - 1e-12,
        "sampled_bilipschitz_bound": distance_ratio.min() >= amplitude * slope_grid.min() - 1e-12,
    }
    outputs = {
        "description": "Deterministic original-price identities; no training, no performance claim.",
        "dependency_sha256": {str(p.relative_to(source)): hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in [source / "contract-edit/contract_edit.py", source / "theory/he_xiong_reference.py"]},
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "contract": {"boundary": boundary, "positive_root": cell.pos, "negative_root": cell.neg,
                     "constant_tail": constant, "right_second_derivative": curvature},
        "near_wall": near_wall,
        "price_spread": {"shift": shift, "right_limit": constant * (1 - math.exp(shift)),
                         "tail": spread_tail, "joins": joins,
                         "value_remainder_identity_max_error": residual_identity_error,
                         "derivative_remainder_identity_max_error": derivative_identity_error,
                         "spread_identity_max_error": spread_identity_error},
        "finite_sample_feature_bank": {"n": n, "singular_values": singular.tolist(),
                                       "condition": float(singular[0] / singular[-1]),
                                       "diagonal": np.diag(features).tolist(),
                                       "max_interpolation_error": float(np.max(np.abs(fitted - target))),
                                       "max_abs_readout": float(np.max(np.abs(coefficients)))},
        "single_margin_and_phase": {"price_alias_max_error": alias_error,
                                   "two_channel_jacobian_singular_values": jacobian_singular.tolist(),
                                   "two_channel_centered_feature_singular_values": centered_singular.tolist(),
                                   "even_readout_sine_target_min_uniform_error": 1.,
                                   "even_readout_sine_target_min_uniform_phase_mse": float(np.mean(np.sin(theta)**2)),
                                   "unit_angular_speed_next_spike_times_for_aliased_phases": [math.pi / 2, 3 * math.pi / 2]},
        "price_only_phase_probes": {"center": center, "amplitude": amplitude,
                                    "sampled_phi_prime_min": float(slope_grid.min()),
                                    "sampled_phi_prime_max": float(slope_grid.max()),
                                    "min_phase_tangent_norm": float(np.min(np.linalg.norm(derivative, axis=1))),
                                    "sampled_secant_chord_ratio_min": float(distance_ratio.min()),
                                    "sampled_secant_chord_ratio_max": float(distance_ratio.max()),
                                    "is_rigorous_interval_certificate": False},
        "population_counterexample": {"law_1": "uniform phase", "law_2": "equal atoms at plus/minus pi/2",
                                      "both_first_harmonic_means": [0., 0.],
                                      "unit_speed_horizon": math.pi / 4,
                                      "event_probability_law_1": .125, "event_probability_law_2": 0.},
        "checks": {name: bool(value) for name, value in checks.items()},
        "all_checks_pass": all(checks.values()),
    }
    if not outputs["all_checks_pass"]:
        raise ArithmeticError(json.dumps(checks))
    return outputs


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--price-source", type=Path,
                        default=Path(__file__).resolve().parents[1] / "hx_reset_bridge/native_source")
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("architecture_results.json"))
    args = parser.parse_args()
    result = run(args.price_source.resolve())
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"all_checks_pass": result["all_checks_pass"], "checks": len(result["checks"]),
                      "output": str(args.output), "script_sha256": result["script_sha256"]}))
