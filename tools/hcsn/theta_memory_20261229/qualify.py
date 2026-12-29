"""Reproducible CPU qualification; independent spectral integrals are the oracle."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
import platform
from pathlib import Path
import time

import numpy as np
import scipy
from scipy.integrate import quad
from scipy.optimize import brentq
from scipy.special import erfcx

from memory import from_tolerance, from_window_parameter, preserved_readout_proposal


def spectral_integral(t, rho):
    if t == 0:
        return 1.0
    alpha = rho * rho * t
    if alpha >= 1:
        value, _ = quad(lambda z: math.exp(-z*z)/(1+z*z/alpha),
                        0, math.inf, epsabs=2e-13, epsrel=2e-13, limit=200)
        return 2*value/(math.pi*math.sqrt(alpha))
    integrand = lambda z: -math.expm1(-z*z)/(z*z+alpha)
    points = [0.0, math.sqrt(alpha), 1.0, math.inf]
    complement = sum(quad(integrand, left, right, epsabs=2e-13, epsrel=2e-13,
                          limit=200)[0] for left, right in zip(points[:-1], points[1:]))
    return 1-2*math.sqrt(alpha)*complement/math.pi


def _dot2_profiles(row, column):
    """Exact-rational references for two-term binary64 dot products; no BLAS."""
    products = [Fraction.from_float(float(a))*Fraction.from_float(float(b))
                for a, b in zip(row, column)]
    assert len(products) == 2
    a, b = products
    rounded_a, rounded_b = Fraction.from_float(float(a)), Fraction.from_float(float(b))
    return {"separate_multiply_add": float(rounded_a+rounded_b),
            "fused_first_product": float(a+rounded_b),
            "fused_second_product": float(rounded_a+b),
            "exact_accumulator": float(a+b)}


def _portable_retention_controls(exponent):
    """Dyadic violation and exact positive control, without random search.

    s=2**exponent, u=ulp(3*s)=2*ulp(s). The exact constrained delta is
    (u,u/3), but materialization is (3*s+u,s+u/2), so exact retained drift
    is -u/2. Separate multiplication gives -u; fused/exact accumulation
    gives -u/2. Both violate the unchanged 1e-10 default retention gate.
    """
    if exponent not in (40, 48, 50):
        raise ValueError("use the three declared binary scale controls")
    scale = math.ldexp(1.0, exponent)
    unit = math.ulp(3.0*scale)
    theta = np.array([[3.0*scale], [scale]])
    design = np.array([[1.0, 0.0]])
    retained = np.array([[1.0, -3.0]])
    target = design @ theta+unit
    analytic_delta = np.array([[unit], [unit/3.0]])
    rounded = theta+analytic_delta
    expected = np.array([[math.nextafter(3.0*scale, math.inf)],
                         [math.nextafter(scale, math.inf)]])
    exact_drift = (Fraction.from_float(float(rounded[0, 0]))
                   -3*Fraction.from_float(float(rounded[1, 0])))
    profiles = _dot2_profiles(retained[0], rounded[:, 0])
    original_profiles = _dot2_profiles(retained[0], theta[:, 0])
    exact_unit = Fraction.from_float(unit)
    tolerance = 1e-10
    actual_drift = float(np.linalg.norm(retained @ rounded-retained @ theta))
    linearized_drift = float(np.linalg.norm(retained @ analytic_delta))
    rejection = ""
    try:
        preserved_readout_proposal(theta, design, target, retained)
    except ValueError as error:
        rejection = str(error)
    # Only inspect the refused candidate under a different diagnostic profile.
    # This is not qualification: the unchanged default call above MUST refuse.
    diagnostic_error, candidate_matches = "", False
    try:
        candidate, _ = preserved_readout_proposal(
            theta, design, target, retained, retention_tolerance=1.0,
        )
        candidate_matches = bool(np.array_equal(candidate, expected))
    except ValueError as error:
        diagnostic_error = str(error)
    oracle_passed = (
        np.array_equal(rounded, expected) and exact_drift == -exact_unit/2
        and all(value == 0.0 for value in original_profiles.values())
        and all(abs(value) >= unit/2 for value in profiles.values())
        and unit/2 > tolerance)
    negative = dict(
        name=f"portable_materialized_retention_violation_pow2_{exponent}",
        passed=bool(oracle_passed and candidate_matches and actual_drift >= unit/2
                    and linearized_drift < tolerance
                    and rejection == "materialized candidate violates affine retention tolerance"),
        exponent=exponent, scale=scale, unit=unit,
        qualification_retention_tolerance=tolerance,
        exact_materialized_drift=str(exact_drift), rounded_dot_profiles=profiles,
        oracle_candidate_hex=[float(x).hex() for x in expected[:, 0]],
        actual_candidate_matches_oracle=candidate_matches,
        actual_materialized_drift=actual_drift, linearized_drift=linearized_drift,
        default_gate_rejection=rejection,
        diagnostic_retention_tolerance=1.0, diagnostic_error=diagnostic_error,
        diagnostic_candidate_is_not_admitted=True)
    # delta=(3*u,u) materializes exactly and must pass the original default gate.
    positive_expected = theta+np.array([[3.0*unit], [unit]])
    positive_error, positive_matches, positive_drift = "", False, None
    try:
        candidate, _ = preserved_readout_proposal(
            theta, design, design @ theta+3.0*unit, retained,
        )
        positive_matches = bool(np.array_equal(candidate, positive_expected))
        positive_drift = float(np.linalg.norm(retained @ candidate-retained @ theta))
    except ValueError as error:
        positive_error = str(error)
    positive_profiles = _dot2_profiles(retained[0], positive_expected[:, 0])
    positive = dict(
        name=f"portable_materialized_retention_positive_pow2_{exponent}",
        passed=bool(positive_matches and positive_drift == 0.0
                    and all(value == 0.0 for value in positive_profiles.values())),
        exponent=exponent, scale=scale, unit=unit,
        qualification_retention_tolerance=tolerance,
        rounded_dot_profiles=positive_profiles,
        oracle_candidate_hex=[float(x).hex() for x in positive_expected[:, 0]],
        actual_candidate_matches_oracle=positive_matches,
        actual_materialized_drift=positive_drift, rejection=positive_error)
    return negative, positive


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("use a fresh result path")
    started = time.perf_counter()
    checks, rows = [], []

    def check(name, passed, **values):
        checks.append(dict(name=name, passed=bool(passed), **values))

    dates = np.concatenate(([0.0], np.logspace(-12, 12, 1001)))
    integral_dates = np.logspace(-6, 6, 13)
    oracle_error = 0.0
    for rho in (0.25, 1.0, 4.0):
        for t in integral_dates:
            oracle_error = max(oracle_error, abs(spectral_integral(t, rho) - erfcx(rho * math.sqrt(t))))
    check("independent_spectral_integral_vs_erfcx", oracle_error < 2e-12,
          max_absolute_error=oracle_error, count=39)

    for tolerance in (1e-3, 1e-5, 1e-7, 1e-9):
        for rho in (0.25, 1.0, 4.0):
            memory = from_tolerance(tolerance, rho=rho)
            actual = memory.kernel(dates)
            reference = erfcx(rho * np.sqrt(dates))
            error = float(np.max(np.abs(actual - reference)))
            row = dict(tolerance=tolerance, rho=rho, modes=memory.size,
                       analytic_uniform_bound=memory.uniform_error_bound,
                       grid_max_absolute_error=error, smallest_rate=float(memory.rates.min()),
                       largest_rate=float(memory.rates.max()))
            rows.append(row)
            check(f"uniform_grid_{tolerance}_{rho}",
                  error <= memory.uniform_error_bound + 2e-14
                  and memory.uniform_error_bound <= tolerance * (1 + 1e-12), **row)
            check(f"monotone_grid_{tolerance}_{rho}", bool(np.all(np.diff(actual) <= 2e-15)),
                  maximum_increase=float(np.diff(actual).max()))

    windowed = []
    for A in (12.0, 24.0, 36.0):
        memory = from_window_parameter(A)
        error = float(np.max(np.abs(memory.kernel(dates) - erfcx(np.sqrt(dates)))))
        row = dict(A=A, modes=memory.size, grid_max_absolute_error=error,
                   finite_tolerance_certified=False,
                   source_example_budget=4 * math.exp(-A))
        windowed.append(row)
        check(f"theta_M5_finite_grid_A{A}", error < 4 * math.exp(-A) + 3e-15, **row)

    memory = from_tolerance(1e-7, rho=1.3)
    rng = np.random.default_rng(20261229)
    state = rng.normal(size=memory.size)
    semigroup_error = 0.0
    for dt in (0.0, 1e-12, 1e-5, 0.2, 10.0, 1e12):
        full = memory.step(state, dt, drive=0.7)
        split = memory.step(memory.step(state, dt * 0.37, drive=0.7), dt * 0.63, drive=0.7)
        semigroup_error = max(semigroup_error, float(np.max(np.abs(full - split))) /
                              max(1.0, float(np.max(np.abs(full)))))
    check("exact_constant_drive_partition", semigroup_error < 2e-15,
          maximum_relative_state_discrepancy=semigroup_error)

    intervals = np.exp(rng.uniform(math.log(0.002), math.log(3.0), size=90))
    amplitudes = rng.normal(size=90)
    event_dates = np.cumsum(intervals)
    state = memory.initial(0.3)
    convolution_errors = []
    for index, dt in enumerate(intervals):
        state = memory.step(state, float(dt), impulse=float(amplitudes[index]))
        now = event_dates[index]
        reference = 0.3 * erfcx(1.3 * math.sqrt(now))
        reference += float(amplitudes[:index+1] @ erfcx(1.3 * np.sqrt(now - event_dates[:index+1])))
        convolution_errors.append(abs(float(memory.output(state)) - reference))
    convolution_bound = memory.uniform_error_bound * (0.3 + float(np.abs(amplitudes).sum()))
    check("irregular_impulse_convolution", max(convolution_errors) <= convolution_bound + 2e-13,
          maximum_error=max(convolution_errors), analytic_bv_bound=convolution_bound,
          event_count=len(intervals))

    state = memory.initial()
    dt_values = np.array([0.02, 0.1, 0.7, 0.013, 1.4, 0.35])
    drive_values = np.array([0.4, -0.7, 0.9, 0.0, 0.2, -0.3])
    boundaries = np.concatenate(([0.0], np.cumsum(dt_values)))
    drive_errors = []
    for i, dt in enumerate(dt_values):
        state = memory.step(state, float(dt), drive=float(drive_values[i]))
        end = boundaries[i+1]
        reference = 0.0
        for j in range(i+1):
            integral, _ = quad(lambda s: erfcx(1.3 * math.sqrt(end-s)),
                               boundaries[j], boundaries[j+1], epsabs=1e-12, epsrel=1e-12)
            reference += drive_values[j] * integral
        drive_errors.append(abs(float(memory.output(state)) - reference))
    drive_bound = memory.uniform_error_bound * float(np.sum(np.abs(drive_values) * dt_values))
    check("piecewise_constant_drive_integral", max(drive_errors) < drive_bound + 2e-12,
          maximum_error=max(drive_errors), analytic_bv_bound=drive_bound)

    horizon_errors = []
    for duration in (0.01, 1.0, 100.0, 1e6):
        exact_gain = (erfcx(1.3 * math.sqrt(duration)) - 1)/(1.3**2)
        exact_gain += 2*math.sqrt(duration)/(1.3*math.sqrt(math.pi))
        horizon_errors.append(abs(memory.finite_horizon_gain(duration)-exact_gain))
    horizon_budgets = memory.uniform_error_bound*np.array([0.01, 1.0, 100.0, 1e6])
    check("reciprocal_finite_horizon_gain", bool(np.all(np.array(horizon_errors) <= horizon_budgets+2e-12)),
          errors=horizon_errors, budgets=horizon_budgets.tolist(),
          finite_bank_dc_gain=float((1/memory.rates) @ memory.weights))

    lowpass_state = memory.initial(0.2)
    lower, upper = 0.2, 0.2
    lowpass_ok = True
    for dt, value in zip(intervals, amplitudes):
        lower, upper = min(lower, value), max(upper, value)
        lowpass_state = memory.lowpass_step(lowpass_state, float(dt), value=float(value))
        lowpass_ok &= bool(np.all(lowpass_state >= lower-2e-14) and np.all(lowpass_state <= upper+2e-14))
    check("separate_normalized_lowpass_gain", lowpass_ok,
          law="dq=rate*(value-q)dt; impulse kernel=-r_prime",
          output=float(memory.output(lowpass_state)), input_lower=float(lower), input_upper=float(upper))

    baseline_dates = np.logspace(-3, 3, 401)
    truth = erfcx(np.sqrt(baseline_dates))
    half_date = brentq(lambda t: erfcx(math.sqrt(t)) - 0.5, 0.0, 5.0)
    one_rate = math.log(2) / half_date
    baseline = dict(
        comparison_scope="declared scalar kernel approximation, unequal state counts",
        no_memory_max_error=float(np.max(truth)),
        single_exponential_rate=one_rate,
        single_exponential_max_error=float(np.max(np.abs(np.exp(-one_rate * baseline_dates)-truth))),
        positive_memory_modes=memory.size,
        positive_memory_max_error=float(np.max(np.abs(from_tolerance(1e-7).kernel(baseline_dates)-truth))),
    )

    # The target is specified independently of the numerical features. No
    # hidden target or semantic information is recovered by the solver.
    edit_memory = from_tolerance(1e-6)
    train_dates = np.logspace(-2, 2, 40)
    heldout_dates = np.exp(np.linspace(math.log(1e-3), math.log(1e3), 81) + 0.013)
    retained_dates = np.array([0.0, 0.2])
    target_fn = lambda t: erfcx(np.sqrt(t)) + 0.05*t*(t-0.2)/(1+t)**3
    x, k = edit_memory.features(train_dates), edit_memory.features(retained_dates)
    theta = edit_memory.weights[:, None]
    targets = target_fn(train_dates)[:, None]
    proposed, metrics = preserved_readout_proposal(
        theta, x, targets, k, rank_rtol=1e-10, feasibility_tolerance=1e-5,
    )
    heldout = edit_memory.features(heldout_dates)
    edit = dict(
        **metrics, train_count=40, heldout_count=81, retained_count=2,
        baseline_train_sse=float(np.sum((x @ theta-targets)**2)),
        edited_train_sse=float(np.sum((x @ proposed-targets)**2)),
        baseline_heldout_sse=float(np.sum((heldout @ theta-target_fn(heldout_dates)[:,None])**2)),
        edited_heldout_sse=float(np.sum((heldout @ proposed-target_fn(heldout_dates)[:,None])**2)),
        actual_retained_drift=float(np.max(np.abs(k @ proposed-k @ theta))),
        changed_clock_retained_drift=float(np.max(np.abs(
            edit_memory.features(retained_dates*1.7) @ (proposed-theta)))),
        signed_readout_minimum=float(proposed.min()),
        dynamics_changed=False, semantic_capability_measured=False,
    )
    edit["heldout_quality_gate_passed"] = edit["edited_heldout_sse"] <= edit["baseline_heldout_sse"]
    edit["candidate_admitted"] = False
    edit["admission_note"] = "pure research proposal; no model activation; heldout gate recorded separately"
    check("frozen_readout_retention", edit["actual_retained_drift"] < 1e-10,
          actual_retained_drift=edit["actual_retained_drift"])
    check("direct_readout_anchor_fit", edit["edited_train_sse"] < edit["baseline_train_sse"],
          before=edit["baseline_train_sse"], after=edit["edited_train_sse"])
    check("returned_candidate_diagnostics",
          metrics["affine_retention_error"] == float(np.linalg.norm(k @ proposed-k @ theta))
          and metrics["update_norm"] == float(np.linalg.norm(proposed-theta))
          and metrics["edit_residual"] == float(np.linalg.norm(x @ proposed-targets)),
          constraints_evaluated_on=metrics["constraints_evaluated_on"])
    # Held-out quality is reported, not used to alter or select the update.
    for name, design, target, retained in [
        ("conflicting_retained_target", k[:1], k[:1] @ theta+0.01, k),
        ("full_preservation_exhaustion", x[:1], x[:1] @ theta+0.01, np.eye(len(theta))),
    ]:
        rejected = False
        try:
            preserved_readout_proposal(theta, design, target, retained)
        except ValueError:
            rejected = True
        check(name, rejected)

    # Exact-arithmetic K Delta=0 is insufficient: adding a small update to a
    # large base readout rounds each coordinate differently. These independent
    # two-coordinate constructions passed the old, delta-only gates.
    rounding_x = np.array([[1.0, 0.0]])
    rounding_k = np.array([[1.0, -3.0]])
    analytic_delta = np.array([[0.5], [1.0/6.0]])
    legacy_rounding_observations = []
    for scale in (1e12, 1e14, 1e15):
        rounding_theta = np.array([[3.0*scale], [scale]])
        rounding_target = rounding_x @ rounding_theta+0.5
        independently_rounded = rounding_theta+analytic_delta
        actual_drift = float(np.linalg.norm(
            rounding_k @ independently_rounded-rounding_k @ rounding_theta))
        rejection = ""
        try:
            preserved_readout_proposal(
                rounding_theta, rounding_x, rounding_target, rounding_k,
            )
        except ValueError as error:
            rejection = str(error)
        # Keep the exact revision-4 predicate outcome as historical observation.
        # Some BLAS orders return zero here; zero is not a retention violation.
        # Revisions 5 and 6 qualify independent dyadic witnesses instead.
        legacy_rounding_observations.append(dict(
            name=f"materialized_retention_rounding_scale_{scale:g}",
            original_predicate_passed=bool(actual_drift > 1e-10
                and rejection == "materialized candidate violates affine retention tolerance"),
            scale=scale, independent_materialized_drift=actual_drift,
            linearized_drift=float(np.linalg.norm(rounding_k @ analytic_delta)),
            rejection=rejection))

    # Exact-arithmetic K Delta=0 is insufficient: adding a small update to a
    # large base readout rounds each coordinate differently. These independent
    # dyadic fixtures have nonzero materialized drift both with separately
    # rounded products and with an exact two-term sum rounded once.
    rounding_x = np.array([[1.0, 0.0]])
    retention_k = np.array([[1.0, -7.0]])
    retention_delta = np.array([[0.5], [0.5/7.0]])
    linearized_drift = float(np.linalg.norm(retention_k @ retention_delta))
    def separate_products(vector):
        first = float(vector[0, 0])
        second = -7.0 * float(vector[1, 0])
        return first + second
    def single_rounding_sum(vector):
        # Exact products and sum, rounded once to binary64: the FMA path.
        return float(Fraction.from_float(float(vector[0, 0]))
                     - 7 * Fraction.from_float(float(vector[1, 0])))
    for exponent in (43, 46, 49):
        scale = math.ldexp(1.0, exponent)
        rounding_theta = np.array([[7.0*scale], [scale]])
        rounding_target = rounding_x @ rounding_theta+0.5
        independently_rounded = rounding_theta+retention_delta
        actual_drift = float(np.linalg.norm(
            retention_k @ independently_rounded-retention_k @ rounding_theta))
        separate_drift = separate_products(independently_rounded)-separate_products(rounding_theta)
        single_rounding_drift = single_rounding_sum(independently_rounded)-single_rounding_sum(rounding_theta)
        rejection = ""
        try:
            preserved_readout_proposal(
                rounding_theta, rounding_x, rounding_target, retention_k,
            )
        except ValueError as error:
            rejection = str(error)
        check(f"materialized_retention_dyadic_p{exponent}",
              actual_drift > 1e-10
              and abs(separate_drift) > 1e-10 and abs(single_rounding_drift) > 1e-10
              and linearized_drift < 1e-15
              and rejection == "materialized candidate violates affine retention tolerance",
              exponent=exponent, scale=scale, independent_materialized_drift=actual_drift,
              separate_products_drift=separate_drift,
              exact_sum_rounded_once_drift=single_rounding_drift,
              linearized_drift=linearized_drift,
              rejection=rejection)

    for exponent in (40, 48, 50):
        checks.extend(_portable_retention_controls(exponent))

    # Keep the original, independent update-norm control unchanged.
    rounding_k = np.array([[1.0, -3.0]])
    analytic_delta = np.array([[0.5], [1.0/6.0]])
    rounding_theta = np.array([[3e14], [1e14]])
    rounding_target = rounding_x @ rounding_theta+0.5
    actual_update_norm = float(np.linalg.norm(rounding_theta+analytic_delta-rounding_theta))
    analytic_update_norm = float(np.linalg.norm(analytic_delta))
    norm_budget = 0.528
    rejection = ""
    try:
        preserved_readout_proposal(
            rounding_theta, rounding_x, rounding_target, rounding_k,
            # Relax retention here so this control isolates the actual norm gate.
            retention_tolerance=1.0, max_update_norm=norm_budget,
        )
    except ValueError as error:
        rejection = str(error)
    check("materialized_update_norm_rounding",
          analytic_update_norm < norm_budget < actual_update_norm
          and rejection == "materialized candidate exceeds the declared update norm budget",
          proposed_delta_norm=analytic_update_norm, actual_update_norm=actual_update_norm,
          max_update_norm=norm_budget, rejection=rejection)

    files = [Path(__file__), Path(__file__).with_name("memory.py")]
    result = dict(
        schema="hepta.theta-positive-memory.qualification.v1", qualification_revision=6,
        seed=20261229,
        source_theta_commit="787f82f0da061dcf0d4fec34ce8143e9784610d1",
        source_mode_count_blob="17421aa1315e6f5e8e05d8263c1574e5f0bae2c9",
        source_constructor_blob="a4423448cd94ab2749ef59713330540ffea92dfa",
        execution="local CPU F64", pretrained_models_used=False, gradient_updates=0,
        environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
        checked=len(checks), passed=sum(row["passed"] for row in checks),
        checks=checks, uniform_construction=rows, windowed_construction=windowed,
        legacy_rounding_observations=legacy_rounding_observations,
        kernel_baselines=baseline, frozen_readout_edit=edit,
        elapsed_seconds=time.perf_counter()-started,
        source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
        scope="scalar memory implementation and synthetic frozen-feature readout, not a trained foundation model",
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({key:result[key] for key in ["checked","passed","elapsed_seconds","frozen_readout_edit","kernel_baselines"]}, indent=2))
    if result["passed"] != result["checked"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
