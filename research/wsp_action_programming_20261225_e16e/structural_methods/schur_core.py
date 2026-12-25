"""Synthetic fixed-readout Schur identities; no model or paper benchmark execution."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import time

if __name__ == "__main__":
    for thread_variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[thread_variable] = "1"
import numpy


def weighted_error(residual, sample_weights):
    return float(numpy.sum(sample_weights[:, None] * numpy.square(residual)))


def absorb_readout(retained_features, removed_features, removed_readout, sample_weights, rank_cutoff):
    arrays = (retained_features, removed_features, removed_readout, sample_weights)
    if not all(numpy.isfinite(array).all() for array in arrays):
        raise ValueError("nonfinite_input")
    if retained_features.ndim != 2 or removed_features.ndim != 2 or removed_readout.ndim != 2:
        raise ValueError("matrix_shape_required")
    if sample_weights.shape != (retained_features.shape[0],) or removed_features.shape[0] != len(sample_weights):
        raise ValueError("sample_shape_mismatch")
    if removed_features.shape[1] != removed_readout.shape[0] or numpy.any(sample_weights < 0):
        raise ValueError("readout_or_weight_mismatch")
    if not numpy.isclose(sample_weights.sum(), 1.0) or not 0 < rank_cutoff < 1:
        raise ValueError("normalized_weights_and_rank_cutoff_required")
    square_root_weights = numpy.sqrt(sample_weights)[:, None]
    weighted_retained = square_root_weights * retained_features
    weighted_removed = square_root_weights * removed_features
    removed_output = weighted_removed @ removed_readout
    left_basis, singular_values, right_basis = numpy.linalg.svd(weighted_retained, full_matrices=False)
    active_values = singular_values > rank_cutoff * singular_values.max(initial=0.0)
    active_right = right_basis[active_values].T
    active_left = left_basis[:, active_values]
    active_singular_values = singular_values[active_values]
    transfer = (active_right / active_singular_values) @ (active_left.T @ removed_output)
    gram_pseudoinverse = (active_right / numpy.square(active_singular_values)) @ active_right.T
    retained_gram = weighted_retained.T @ weighted_retained
    cross_gram = weighted_retained.T @ weighted_removed
    removed_gram = weighted_removed.T @ weighted_removed
    schur_residual = removed_gram - cross_gram.T @ gram_pseudoinverse @ cross_gram
    schur_residual = (schur_residual + schur_residual.T) / 2.0
    prediction = float(numpy.trace(removed_readout.T @ schur_residual @ removed_readout))
    residual = weighted_retained @ transfer - removed_output
    least_squares_transfer = numpy.linalg.lstsq(weighted_retained, removed_output, rcond=rank_cutoff)[0]
    return {
        "transfer": transfer,
        "retained_gram": retained_gram,
        "cross_gram": cross_gram,
        "removed_gram": removed_gram,
        "observed_error": float(numpy.sum(numpy.square(residual))),
        "schur_prediction": prediction,
        "minimum_schur_eigenvalue": float(numpy.linalg.eigvalsh(schur_residual).min()),
        "rank": int(numpy.count_nonzero(active_values)),
        "normal_equation_residual": float(numpy.linalg.norm(weighted_retained.T @ residual)),
        "lstsq_transfer_discrepancy": float(numpy.linalg.norm(transfer - least_squares_transfer)),
    }


def summarize_fit(fit):
    return {name: value for name, value in fit.items() if not isinstance(value, numpy.ndarray)}


def run_suite(random_seed, relative_tolerance, rank_cutoff):
    generator = numpy.random.default_rng(random_seed)
    sample_count = 64
    orthogonal_features = numpy.linalg.qr(generator.normal(size=(sample_count, 11)))[0] * numpy.sqrt(sample_count)
    retained_features = orthogonal_features[:, :5]
    independent_features = orthogonal_features[:, 5:8]
    sample_weights = numpy.full(sample_count, 1.0 / sample_count)
    transfer_map = generator.normal(size=(5, 3))
    removed_readout = numpy.array([[1.0, 0.5, -0.25], [0.3, -0.7, 0.1], [-0.2, 0.4, 1.5]])
    retained_readout = generator.normal(size=(5, 3))
    exact_removed = retained_features @ transfer_map
    residual_scales = numpy.array([0.125, 0.5, 1.0])
    full_rank_removed = exact_removed + independent_features * residual_scales
    cases = {}

    def record_case(case_name, operation):
        try:
            details = operation()
            details["passed"] = bool(details["passed"])
            cases[case_name] = details
        except Exception as exception:
            cases[case_name] = {"passed": False, "failure_type": type(exception).__name__, "detail": str(exception)}

    def close_values(observed, expected):
        return bool(numpy.allclose(observed, expected, atol=relative_tolerance, rtol=relative_tolerance))

    def exact_redundancy():
        fit = absorb_readout(retained_features, exact_removed, removed_readout, sample_weights, rank_cutoff)
        original_output = retained_features @ retained_readout + exact_removed @ removed_readout
        edited_readout = retained_readout + fit["transfer"]
        edited_output = retained_features @ edited_readout
        saved_bytes = retained_readout.tobytes()
        restored_readout = edited_readout.copy()
        restored_readout[...] = retained_readout
        return {**summarize_fit(fit), "readout_maximum_error": float(numpy.max(numpy.abs(edited_output - original_output))),
                "rollback_bytes_equal": restored_readout.tobytes() == saved_bytes,
                "passed": close_values(edited_output, original_output) and close_values(fit["transfer"], transfer_map @ removed_readout)}

    def full_rank_prediction():
        fit = absorb_readout(retained_features, full_rank_removed, removed_readout, sample_weights, rank_cutoff)
        expected_error = float(numpy.sum(numpy.square(residual_scales[:, None] * removed_readout)))
        normal_transfer = numpy.linalg.solve(fit["retained_gram"], fit["cross_gram"] @ removed_readout)
        combined_rank = int(numpy.linalg.matrix_rank(numpy.column_stack((retained_features, full_rank_removed))))
        return {**summarize_fit(fit), "known_orthogonal_residual_error": expected_error, "combined_feature_rank": combined_rank,
                "passed": combined_rank == 8 and expected_error > 0 and close_values(fit["schur_prediction"], expected_error)
                and close_values(fit["observed_error"], expected_error) and close_values(fit["transfer"], normal_transfer)}

    def missing_and_scrambled_compensation():
        correct = absorb_readout(retained_features, full_rank_removed, removed_readout, sample_weights, rank_cutoff)
        scrambled = absorb_readout(retained_features, full_rank_removed[generator.permutation(sample_count)], removed_readout, sample_weights, rank_cutoff)
        target_output = full_rank_removed @ removed_readout
        no_compensation_error = weighted_error(target_output, sample_weights)
        scrambled_error = weighted_error(retained_features @ scrambled["transfer"] - target_output, sample_weights)
        return {"optimal_error": correct["observed_error"], "no_compensation_error": no_compensation_error,
                "scrambled_pairing_error_on_original_rows": scrambled_error,
                "passed": min(no_compensation_error, scrambled_error) > correct["observed_error"] + 1e-3}

    def singular_features():
        dependent_features = numpy.column_stack((retained_features[:, 0], retained_features[:, 1],
                                retained_features[:, 0] + 2 * retained_features[:, 1], numpy.zeros(sample_count), 3 * retained_features[:, 2]))
        dependent_removed = dependent_features @ transfer_map + 0.2 * independent_features
        fit = absorb_readout(dependent_features, dependent_removed, removed_readout, sample_weights, rank_cutoff)
        try:
            numpy.linalg.solve(fit["retained_gram"], fit["cross_gram"] @ removed_readout)
            direct_solve_status = "unexpected_success"
        except numpy.linalg.LinAlgError:
            direct_solve_status = "expected_singular_failure"
        null_directions = numpy.linalg.svd(dependent_features, full_matrices=False)[2][fit["rank"]:].T
        alternative = fit["transfer"] + null_directions @ numpy.ones((null_directions.shape[1], 3))
        alternative_error = weighted_error(dependent_features @ alternative - dependent_removed @ removed_readout, sample_weights)
        return {**summarize_fit(fit), "direct_solve_status": direct_solve_status, "alternative_error": alternative_error,
                "minimum_norm_transfer": float(numpy.linalg.norm(fit["transfer"])), "nullspace_perturbed_norm": float(numpy.linalg.norm(alternative)),
                "passed": fit["rank"] == 3 and direct_solve_status == "expected_singular_failure"
                and close_values(fit["observed_error"], fit["schur_prediction"]) and close_values(alternative_error, fit["observed_error"])
                and numpy.linalg.norm(alternative) > numpy.linalg.norm(fit["transfer"])
                and fit["lstsq_transfer_discrepancy"] < relative_tolerance}

    def output_cancellation():
        canceling_features = numpy.column_stack((independent_features[:, 0], independent_features[:, 0]))
        canceling_readout = numpy.array([[1.0, 0.0, -1.0], [-1.0, 0.0, 1.0]])
        fit = absorb_readout(retained_features, canceling_features, canceling_readout, sample_weights, rank_cutoff)
        feature_residual_energy = weighted_error(canceling_features, sample_weights)
        return {**summarize_fit(fit), "unrepresentable_feature_energy": feature_residual_energy,
                "passed": feature_residual_energy > 1 and close_values(fit["observed_error"], 0) and close_values(fit["schur_prediction"], 0)}

    def weighted_affine_bias():
        unequal_weights = numpy.arange(1, sample_count + 1, dtype=float)
        unequal_weights /= unequal_weights.sum()
        shifted_retained = retained_features + numpy.arange(1.0, 6.0)
        shifted_removed = shifted_retained @ transfer_map + numpy.array([1.0, -2.0, 3.0])
        fixed = absorb_readout(shifted_retained, shifted_removed, removed_readout, unequal_weights, rank_cutoff)
        augmented = absorb_readout(numpy.column_stack((shifted_retained, numpy.ones(sample_count))), shifted_removed, removed_readout, unequal_weights, rank_cutoff)
        retained_mean = unequal_weights @ shifted_retained
        removed_mean = unequal_weights @ shifted_removed
        centered = absorb_readout(shifted_retained - retained_mean, shifted_removed - removed_mean, removed_readout, unequal_weights, rank_cutoff)
        bias_transfer = removed_mean @ removed_readout - retained_mean @ centered["transfer"]
        centered_error = weighted_error(shifted_retained @ centered["transfer"] + bias_transfer - shifted_removed @ removed_readout, unequal_weights)
        return {"fixed_bias_error": fixed["observed_error"], "constant_column_error": augmented["observed_error"],
                "centered_with_bias_restoration_error": centered_error, "sample_weight_sum": float(unequal_weights.sum()),
                "passed": fixed["observed_error"] > 1e-4 and close_values(augmented["observed_error"], 0) and close_values(centered_error, 0)}

    def ridge_objective_distinction():
        fit = absorb_readout(retained_features, exact_removed, removed_readout, sample_weights, rank_cutoff)
        ridge_strength = 0.05
        regularized_gram = fit["retained_gram"] + ridge_strength * numpy.eye(retained_features.shape[1])
        regularized_transfer = numpy.linalg.solve(regularized_gram, fit["cross_gram"] @ removed_readout)
        observed_error = weighted_error(retained_features @ regularized_transfer - exact_removed @ removed_readout, sample_weights)
        penalty = ridge_strength * float(numpy.sum(numpy.square(regularized_transfer)))
        regularized_schur = fit["removed_gram"] - fit["cross_gram"].T @ numpy.linalg.solve(regularized_gram, fit["cross_gram"])
        objective_prediction = float(numpy.trace(removed_readout.T @ regularized_schur @ removed_readout))
        return {"ridge_strength": ridge_strength, "unregularized_error": fit["observed_error"], "observed_error": observed_error,
                "penalty": penalty, "regularized_schur_objective": objective_prediction,
                "passed": observed_error > 1e-5 and penalty > 0 and close_values(observed_error + penalty, objective_prediction)
                and not close_values(observed_error, objective_prediction)}

    def distribution_shift_control():
        fit = absorb_readout(retained_features, exact_removed, removed_readout, sample_weights, rank_cutoff)
        shifted_removed = exact_removed + independent_features
        shifted_error = weighted_error(retained_features @ fit["transfer"] - shifted_removed @ removed_readout, sample_weights)
        return {"calibration_error": fit["observed_error"], "shifted_synthetic_error": shifted_error,
                "passed": close_values(fit["observed_error"], 0) and shifted_error > 1}

    for case_name, operation in (("exact_redundancy", exact_redundancy), ("full_rank_prediction", full_rank_prediction),
            ("negative_compensation_controls", missing_and_scrambled_compensation), ("singular_features", singular_features),
            ("output_cancellation", output_cancellation), ("weighted_affine_bias", weighted_affine_bias),
            ("ridge_objective_distinction", ridge_objective_distinction), ("distribution_shift_control", distribution_shift_control)):
        record_case(case_name, operation)
    return cases


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (15, 18))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=20261225)
    parser.add_argument("--relative-tolerance", type=float, default=1e-10)
    parser.add_argument("--rank-cutoff", type=float, default=1e-12)
    arguments = parser.parse_args()
    if not 0 <= arguments.seed < 2**32 or not 0 < arguments.relative_tolerance < 1e-3 or not 0 < arguments.rank_cutoff < 1e-3:
        parser.error("seed and tolerances outside supported bounds")
    result = {"schema": "synthetic-schur-readout-core-v1", "scope": "synthetic/core-only", "seed": arguments.seed,
              "relative_tolerance": arguments.relative_tolerance, "rank_cutoff": arguments.rank_cutoff,
              "numpy_version": numpy.__version__, "fixture_rows": 64, "maximum_feature_columns": 11,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "real_checkpoints": 0, "teacher_calls": 0, "model_forwards": 0, "gradient_steps": 0,
              "paid_api_calls": 0, "paper_benchmark_reproduced": False, "hepta_validation": False}
    try:
        result["cases"] = run_suite(arguments.seed, arguments.relative_tolerance, arguments.rank_cutoff)
        result["completed"] = True
        result["all_passed"] = all(case["passed"] for case in result["cases"].values())
    except Exception as exception:
        result.update(completed=False, all_passed=False, failure_type=type(exception).__name__, detail=str(exception))
    result["process_cpu_seconds"] = time.process_time()
    result["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 0 if result["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
