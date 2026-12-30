"""Targeted read-only checks of one immutable root-solver source snapshot."""

import hashlib
import json
from pathlib import Path
import sys
import types

import numpy as np

from independent_theory_checks import oracle


def main():
    here = Path(__file__).resolve().parent
    source_path = here.parents[1] / "tools/parameter_field/stable_transport.py"
    source = source_path.read_bytes()
    module = types.ModuleType("stable_transport_independent_review_snapshot")
    module.__file__ = str(source_path)
    sys.modules[module.__name__] = module
    exec(compile(source, str(source_path), "exec"), module.__dict__)
    checks, measurements = [], {}

    def check(name, condition, **values):
        checks.append(dict(name=name, passed=bool(condition), **values))

    def expect_error(name, expected, call):
        try:
            call()
        except Exception as error:
            check(name, type(error).__name__ == expected,
                  exception=type(error).__name__, message=str(error))
        else:
            check(name, False, exception=None)

    h = np.array([[1., 1.], [2., 2.], [3., 3.]])
    target = np.array([[1., -1.], [0., 0.], [0., 0.]])
    prior = np.zeros((2, 2))
    expect_error("initial_duplicate_column_counterexample_rejected",
                 "IllConditionedReadoutError",
                 lambda: module.solve_stable_readout(h, target, prior, ridge=0.0))
    bounded = module.solve_stable_readout(h, target, prior, ridge=0.0, radius=0.01)
    expected = np.array([[0.005, -0.005], [0.005, -0.005]])
    check("duplicate_columns_bounded_path_matches_analytic",
          np.linalg.norm(bounded.field.T - expected) < 2e-12,
          error=float(np.linalg.norm(bounded.field.T - expected)))
    check("duplicate_columns_positive_multiplier",
          bounded.diagnostics["trust_multiplier"] > 0
          and bounded.diagnostics["unresolved_undamped_inverse_skipped"])
    check("duplicate_columns_stored_stationarity",
          bounded.diagnostics["stored_kkt_stationarity_norm"] < 2e-11,
          norm=bounded.diagnostics["stored_kkt_stationarity_norm"])
    regularized = module.solve_stable_readout(h, target, prior, ridge=0.2)
    expected_regularized, _ = oracle(h / np.sqrt(3), target / np.sqrt(3), ridge=0.2)
    check("duplicate_columns_positive_ridge_matches_dense_oracle",
          np.linalg.norm(regularized.field.T - expected_regularized) < 2e-12)
    measurements["repaired_duplicate_columns"] = dict(
        bounded_field=bounded.field.tolist(), bounded_diagnostics=bounded.diagnostics,
        positive_ridge_field=regularized.field.tolist())

    exact_zero = module.solve_stable_readout(
        np.diag([1., 0.]), np.array([[1., -1.], [0., 0.]]), prior, ridge=0.0)
    check("computed_exact_zero_direction_still_supported",
          np.linalg.norm(exact_zero.field.T - np.array([[1., -1.], [0., 0.]])) < 2e-12)
    tiny = 1e-18
    preserved = module.solve_stable_readout(
        np.diag([1., tiny]), np.array([[0., 0.], [1., -1.]]), prior,
        ridge=0.5 * tiny ** 2)
    actual_prediction = np.diag([1., tiny]) @ preserved.field.T
    check("positive_ridge_keeps_below_rank_threshold_direction",
          np.linalg.norm(actual_prediction - np.array([[0., 0.], [0.5, -0.5]])) < 2e-12
          and preserved.diagnostics["singular_directions_discarded"] == 0)
    measurements["small_positive_damping"] = dict(prediction=actual_prediction.tolist(),
                                                 damping=preserved.diagnostics["effective_damping"])

    rng = np.random.default_rng(202612309713)
    old_hidden, new_hidden = rng.normal(size=(5, 2)), rng.normal(size=(5, 3))
    old_head, new_prior = rng.normal(size=(4, 2)), rng.normal(size=(4, 3))
    weights = np.array([0.2, 0.0, 1.7, 0.3, 0.6])
    basis = rng.normal(size=(3, 3))
    metric = basis.T @ basis + 0.4 * np.eye(3)
    logits = old_hidden @ old_head.T
    residual = logits - new_hidden @ new_prior.T
    residual -= residual.mean(axis=1, keepdims=True)
    expected_delta, expected_mu = oracle(np.sqrt(weights)[:, None] * new_hidden,
        np.sqrt(weights)[:, None] * residual, ridge=0.3, radius=0.25, metric=metric)
    transported = module.stable_transport_readout(old_hidden, new_hidden, old_head,
        proposed_field=new_prior, ridge=0.3, radius=0.25,
        row_weights=weights, feature_metric=metric)
    error = float(np.linalg.norm(transported.field.T - new_prior.T - expected_delta))
    check("width_change_weighted_metric_matches_independent_kkt", error < 2e-11, error=error)
    check("width_change_multiplier_matches_independent_kkt",
          abs(transported.diagnostics["trust_multiplier"] - expected_mu) < 2e-10)
    check("explicit_weight_mass_not_renormalized",
          abs(transported.diagnostics["row_weight_sum"] - weights.sum()) < 1e-14)
    transform = np.array([[2., 0.4, 0.], [0., 0.25, 0.2], [0., 0., 3.]])
    changed_prior = np.linalg.solve(transform, new_prior.T).T
    changed = module.solve_stable_readout(new_hidden @ transform, logits, changed_prior,
        ridge=0.3, radius=0.25, row_weights=weights,
        feature_metric=transform.T @ metric @ transform)
    coordinate_error = float(np.linalg.norm(transform @ changed.field.T - transported.field.T))
    check("root_general_coordinate_metric_covariance", coordinate_error < 3e-11, error=coordinate_error)
    measurements["weighted_metric_width_change"] = dict(oracle_error=error,
        coordinate_error=coordinate_error, diagnostics=transported.diagnostics)

    one_hidden = np.array([[1.]])
    one_target = np.array([[1., -1.]])
    float64_prior = np.array([[1. / 3], [-1. / 3]])
    expect_error("zero_radius_inexact_storage_rejected", "StoredBudgetError",
        lambda: module.solve_stable_readout(one_hidden, one_target, float64_prior,
                                            radius=0, storage_dtype="float32"))
    no_change = module.solve_stable_readout(one_hidden, one_target, float64_prior,
                                            radius=0, storage_dtype="float64")
    check("zero_radius_exact_storage_preserved",
          np.array_equal(no_change.field, float64_prior)
          and no_change.diagnostics["trust_multiplier"] is None)
    strict_radius = float(np.linalg.norm(float64_prior))
    expect_error("strict_stored_rounding_overshoot_rejected", "StoredBudgetError",
        lambda: module.solve_stable_readout(one_hidden, one_target, np.zeros((2, 1)),
            radius=strict_radius, storage_dtype="float32", budget_atol=0, budget_rtol=0))
    small_scale = 2.0 ** -10
    tolerant = module.solve_stable_readout(one_hidden, small_scale * one_target,
        np.zeros((2, 1)), radius=small_scale * strict_radius, storage_dtype="float32")
    diag = tolerant.diagnostics
    check("declared_budget_tolerance_has_distinct_scope",
          diag["stored_metric_update_norm"] > diag["radius"]
          and diag["stored_metric_update_norm"] <= diag["stored_budget_limit"])
    check("float32_replay_label_does_not_claim_native",
          diag["replay_compute_dtype"] == "float64"
          and diag["native_storage_dtype_replay"] is False)
    measurements["tolerance_is_not_strict_feasibility"] = {
        key: diag[key] for key in ("radius", "stored_metric_update_norm",
            "stored_budget_limit", "primal_minus_dual_float64", "replay_compute_dtype",
            "native_storage_dtype_replay")}

    receipt_path = here / "implementation_review_results.json"
    receipt = json.loads(receipt_path.read_text())
    receipt["repaired_review"] = dict(
        source_sha256=hashlib.sha256(source).hexdigest(),
        review_script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        check_count=len(checks), all_passed=all(item["passed"] for item in checks),
        failed=[item["name"] for item in checks if not item["passed"]],
        checks=checks, measurements=measurements,
        execution="Source read once and compiled from immutable bytes; root file not modified.",
        full_root_suite_rerun=False, scope="Targeted fix and mathematical-control review only.")
    receipt_path.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: receipt["repaired_review"][key]
                      for key in ("source_sha256", "check_count", "all_passed", "failed")}))
    if not receipt["repaired_review"]["all_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
