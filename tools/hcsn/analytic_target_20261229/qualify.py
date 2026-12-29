"""Known-target checks of a fixed analytic positive-weight compiler."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import time
import numpy as np
import scipy
from scipy.integrate import quad
from scipy.special import erfcx
from compiler import (ANCHOR_ATOL, FROZEN_BANK_SHA256, CompilationRejected,
                      admit_candidate, anchor_outputs, baseline_grid, compile_target,
                      density_ratio, frozen_bank_from_bytes)

HERE = Path(__file__).resolve().parent
OLD_SELECTION_SHA = "8dc8cb5c5488c133e44345cdc64149643386800122e9b9377d5cf101428a5675"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exact_target(dates):
    t = np.asarray(dates, dtype=np.float64)
    inverse = 1 / (1 + t)
    return erfcx(np.sqrt(t)) + .05 * (t * inverse) * ((t - .2) * inverse) * inverse


def positive_density_integral(t):
    # Independent density; no call to density_ratio or any finite bank.
    # lambda=exp(2*s), s=log(sqrt(lambda)).
    minimum_density, evaluations = math.inf, 0
    def integrand(s):
        nonlocal minimum_density, evaluations
        u = math.exp(s)
        rate = u * u
        base = (2 / math.pi) * u / (1 + rate)
        perturbation = .1 * rate * math.exp(-rate) * (1 - 2.2 * rate + .6 * rate * rate)
        density = base + perturbation
        minimum_density = min(minimum_density, density)
        evaluations += 1
        if not math.isfinite(density) or density < 0:
            raise ArithmeticError("independent positive density evaluation failed")
        return math.exp(-t * rate) * density
    cuts = [-40., -20., -10., -5., -2., 0., 2., 5., 10., 20., 40.]
    values = [quad(integrand, lo, hi, epsabs=2e-15, epsrel=2e-13, limit=150)
              for lo, hi in zip(cuts, cuts[1:])]
    low = math.exp(-80)
    tail_bound = (4 / math.pi * math.exp(-40)
                  + .05 * low * (1 + 2.2 * low + .6 * low * low) + 1e-100)
    return {"value": math.fsum(v for v, _ in values),
            "quadrature_error_estimate": math.fsum(e for _, e in values),
            "analytic_truncation_tail_bound": tail_bound,
            "minimum_sampled_transformed_density": minimum_density,
            "integrand_evaluations": evaluations}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "RESULTS.portable_v2.json")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("refusing to overwrite a completed qualification")
    started = time.perf_counter()
    old = HERE.parent / "theta_edit_selection_20261229"
    old_paths = sorted(p for p in old.iterdir() if p.is_file())
    old_paths += sorted(p for p in (HERE.parent / "theta_memory_20261229").iterdir() if p.is_file())
    old_before = {str(p.relative_to(HERE.parent)): sha(p) for p in old_paths}
    lock_path = old / "SELECTION.lock.json"
    if sha(lock_path) != OLD_SELECTION_SHA:
        raise ValueError("frozen source selection SHA mismatch")
    lock = json.loads(lock_path.read_text())
    bank_bytes = (HERE / "FROZEN_BANK.json").read_bytes()
    rates, prior, bank = frozen_bank_from_bytes(bank_bytes)
    checks = []
    def check(name, passed, **detail):
        checks.append({"name": name, "passed": bool(passed), **detail})
    canonical_rates, canonical_weights, geometry = baseline_grid()
    check("frozen_bank_content_sha256_before_parse",
          hashlib.sha256(bank_bytes).hexdigest() == FROZEN_BANK_SHA256,
          expected_sha256=FROZEN_BANK_SHA256)
    check("frozen_bank_identity", bank["source_selection_sha256"] == OLD_SELECTION_SHA
          and np.array_equal(rates, lock["fixture"]["rates"])
          and np.array_equal(prior, lock["prior"]))
    geometry_relative_tolerance = 64 * np.finfo(float).eps
    geometry_comparison = {
        "relative_tolerance": geometry_relative_tolerance,
        "rate_maximum_absolute_difference": float(np.max(np.abs(canonical_rates-rates))),
        "rate_maximum_relative_difference": float(np.max(np.abs(canonical_rates-rates)/rates)),
        "weight_maximum_absolute_difference": float(np.max(np.abs(canonical_weights-prior))),
        "weight_maximum_relative_difference": float(np.max(np.abs(canonical_weights-prior)/prior)),
        "rates_bitwise_equal": bool(np.array_equal(rates, canonical_rates)),
        "weights_bitwise_equal": bool(np.array_equal(prior, canonical_weights)),
        "scope": "Numerical formula consistency only; input identity uses the SHA256-bound frozen values.",
    }
    check("regenerated_grid_geometry_consistency", len(rates) == 151
          and geometry_comparison["rate_maximum_relative_difference"] <= geometry_relative_tolerance
          and geometry_comparison["weight_maximum_relative_difference"] <= geometry_relative_tolerance,
          **geometry_comparison)
    compiled = compile_target(rates, prior)
    check("actual_candidate_admitted", compiled.metadata["constraints"]["admitted"])
    old_actual = anchor_outputs(rates, prior)
    old_recorded = np.asarray(lock["baseline"]["constraints"]["anchor_before"])
    historical_anchor_atol = 8 * np.finfo(float).eps
    historical_anchor_drift = float(np.max(np.abs(old_actual-old_recorded)))
    check("old_recorded_two_anchor_numerical_agreement", historical_anchor_drift <= historical_anchor_atol,
          maximum_absolute_difference=historical_anchor_drift, absolute_tolerance=historical_anchor_atol,
          bitwise_equal=bool(np.array_equal(old_actual, old_recorded)),
          scope="Historical computed-output comparison only; final candidate versus actual baseline anchor gate is unchanged.")
    direct_ratio = 1 + .05 * math.pi * np.sqrt(rates) * (1 + rates) * np.exp(-rates) * (1 - 2.2 * rates + .6 * rates * rates)
    ratio_error = float(np.max(np.abs(density_ratio(rates) - direct_ratio)))
    check("stable_ratio_matches_direct_formula_on_fixed_grid", ratio_error < 3e-15,
          maximum_absolute_difference=ratio_error)
    dates = np.r_[0., np.logspace(-12, 12, 2001)]
    truth, predicted = exact_target(dates), compiled.evaluate(dates)
    design = np.exp(-np.outer(dates, rates))
    baseline = (design @ prior[:, None]).ravel()
    raw = (design @ compiled.unanchored_weights[:, None]).ravel()
    check("fixed_grid_finite_positive_bounded", np.isfinite(predicted).all()
          and np.all(predicted > 0) and np.all(predicted <= 1 + ANCHOR_ATOL))
    check("fixed_grid_nonincreasing", np.max(np.diff(predicted)) <= 3e-15,
          maximum_increment=float(np.max(np.diff(predicted))))
    measured = {}
    for name, values in [("baseline", baseline), ("normalized_analytic", raw), ("anchored_analytic", predicted)]:
        error = values - truth
        peak = int(np.argmax(np.abs(error)))
        measured[name] = {"maximum_absolute_error": float(np.max(np.abs(error))),
                          "maximum_error_date": float(dates[peak]),
                          "mse": float(np.mean(error ** 2)), "value_at_zero": float(values[0])}
    eta = compiled.metadata["transfer"]["eta"]
    check("sampled_transfer_change_within_real_bound_plus_roundoff",
          np.max(np.abs(predicted - raw)) <= abs(eta) + 8 * np.finfo(float).eps,
          sampled_maximum_change=float(np.max(np.abs(predicted - raw))),
          real_arithmetic_bound=abs(eta), roundoff_allowance=8 * np.finfo(float).eps)
    integral_rows = []
    for t in [0., 1e-12, 1e-9, 1e-6, 1e-3, .1, .2, 1., 10., 1e3, 1e6, 1e9, 1e12]:
        integral = positive_density_integral(t)
        analytic = float(exact_target(t))
        error = abs(integral["value"] - analytic)
        check(f"independent_positive_density_integral_at_{t:g}", error <= 3e-13,
              absolute_error=error, absolute_tolerance=3e-13)
        integral_rows.append({"time": t, "closed_form": analytic,
                              "compiled_value": compiled.evaluate(t), "absolute_reference_error": error, **integral})
    check("zero_value_and_actual_anchors", np.max(np.abs(
        anchor_outputs(rates, compiled.weights) - anchor_outputs(rates, prior))) <= ANCHOR_ATOL)
    long_dates = np.array([1e14, 1e16, 1e20])
    long_truth, long_values = exact_target(long_dates), compiled.evaluate(long_dates)
    check("long_tail_evaluations_finite_nonnegative", np.isfinite(long_values).all()
          and np.all(long_values >= 0) and np.isfinite(long_truth).all() and np.all(long_truth > 0))
    check("ratio_extreme_positive_rates_finite", np.isfinite(
        density_ratio(np.array([np.nextafter(0., 1.), 1e-200, 1e200, 1e308]))).all())
    rejections = [
        ("negative_date", lambda: compiled.evaluate(-1.)),
        ("nan_date", lambda: compiled.evaluate(float("nan"))),
        ("infinite_date", lambda: compiled.evaluate(float("inf"))),
        ("zero_rate", lambda: density_ratio([0.])),
        ("negative_rate", lambda: density_ratio([-1.])),
        ("nan_rate", lambda: density_ratio([float("nan")])),
        ("infinite_rate", lambda: density_ratio([float("inf")])),
        ("changed_baseline", lambda: compile_target(rates, prior * 1.00001)),
        ("changed_rate_bank", lambda: compile_target(rates * 1.00001, prior)),
    ]
    negative = compiled.weights.copy(); negative[0] = -1e-8
    moved = compiled.weights.copy(); moved[69] += 1e-4; moved[81] -= 1e-4
    ulp_rate, ulp_prior = rates.copy(), prior.copy()
    ulp_rate[75] = np.nextafter(ulp_rate[75], math.inf)
    ulp_prior[75] = np.nextafter(ulp_prior[75], math.inf)
    rejections += [
        ("nonpositive_candidate", lambda: admit_candidate(rates, prior, negative)),
        ("mass_preserving_anchor_violation", lambda: admit_candidate(rates, prior, moved)),
        ("one_ulp_changed_rate", lambda: compile_target(ulp_rate, prior)),
        ("one_ulp_changed_baseline", lambda: compile_target(rates, ulp_prior)),
        ("changed_frozen_bank_bytes", lambda: frozen_bank_from_bytes(bank_bytes + b" ")),
    ]
    for name, operation in rejections:
        rejection = ""
        try:
            operation()
        except (ValueError, CompilationRejected) as error:
            rejection = str(error)
        check("reject_" + name, bool(rejection), rejection=rejection)
    old_after = {str(p.relative_to(HERE.parent)): sha(p) for p in old_paths}
    check("all_old_experiment_files_unchanged", old_before == old_after)
    ideal_components = {"T": 4.70836477965032e-7, "D_base": 2.390232560145907e-7,
                        "D_extra": 1.7756080041317086e-14}
    evaluated_ideal_bound = 2 * sum(ideal_components.values()) + abs(eta)
    check("finite_grid_within_evaluated_ideal_bound",
          measured["anchored_analytic"]["maximum_absolute_error"] < evaluated_ideal_bound,
          scope="Finite F64 grid consistency only; not a floating-point all-input bound")
    result = {
        "schema": "hepta.hcsn.analytic-target.qualification.v1", "qualification_revision": 2,
        "experiment_type": "Post-counterexample analytic construction for the already-known scalar target; not a new confirmatory generalization contest or preregistered benchmark.",
        "environment": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
        "checked": len(checks), "passed": sum(c["passed"] for c in checks), "checks": checks,
        "all_checks_passed": all(c["passed"] for c in checks), "construction": compiled.metadata,
        "weights": {"rates": rates.tolist(), "baseline": prior.tolist(),
                    "normalized_analytic": compiled.unanchored_weights.tolist(), "final_positive": compiled.weights.tolist()},
        "fixed_grid": {"definition": "[0] concatenated with logspace(-12,12,2001)", "count": len(dates),
                       "dates": dates.tolist(), "closed_form": truth.tolist(), "predictions": predicted.tolist(),
                       "metrics": measured, "role": "Known-target inspection; no node, transfer or parameter choice uses these errors."},
        "independent_density_integrals": integral_rows,
        "long_tail": {"dates": long_dates.tolist(), "closed_form": long_truth.tolist(), "compiled": long_values.tolist(),
                      "relative_error": (np.abs(long_values - long_truth) / long_truth).tolist(),
                      "limitation": "Finite exponential decay cannot match the target algebraic tail in uniform relative error."},
        "source_sha256": {name: sha(HERE / name) for name in ["compiler.py", "qualify.py", "FROZEN_BANK.json"]},
        "regenerated_geometry_comparison": {**geometry_comparison, "formula_parameters": geometry,
                                            "rates": canonical_rates.tolist(), "weights": canonical_weights.tolist()},
        "old_files_before_sha256": old_before, "old_files_after_sha256": old_after,
        "all_time_error_bound": {"formula": "2*(T+D_base+D_extra)+abs(eta_star)",
                                 "independently_derived_ideal_components_approximate": ideal_components,
                                 "evaluated_with_f64_eta_for_scale_only": evaluated_ideal_bound,
                                 "scope": "Ideal real-arithmetic theorem recorded separately; eta_star is the ideal transfer. This is not an all-input F64 bound or the old baseline 1e-6 bound."},
        "elapsed_seconds": time.perf_counter() - started,
        "limits": ["Known analytic scalar target and frozen features only; no semantic knowledge is inferred.",
                   "No fitting, SVD, hyperparameter selection, autodiff, BP or gradient descent is called.",
                   "Two old discrete anchor values are preserved, not arbitrary old inputs.",
                   "Real-arithmetic global theorems and sampled F64 errors are separate evidence.",
                   "No large-model quality or equal-budget training-speed comparison is performed."]}
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({key: result[key] for key in ["checked", "passed", "all_checks_passed", "construction", "elapsed_seconds"]}, indent=2))
    if not result["all_checks_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
