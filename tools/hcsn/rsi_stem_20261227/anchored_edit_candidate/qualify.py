"""Small analytic qualification of the independent fixed-feature candidate."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np

sys.dont_write_bytecode = True
from anchored_edit import Tolerances, hard_edit, ridge_edit


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def accepted(candidate, expected, *, atol=2e-12, rtol=2e-12):
    assert candidate.accepted, candidate.diagnostics
    assert candidate.delta.dtype == np.float64 and not candidate.delta.flags.writeable
    assert np.isfinite(candidate.delta).all()
    np.testing.assert_allclose(candidate.delta, expected, atol=atol, rtol=rtol)
    json.dumps(candidate.diagnostics, allow_nan=False)
    return dict(expected_delta=np.asarray(expected).tolist(),
                actual_delta=candidate.delta.tolist(),
                max_abs_error=float(np.max(np.abs(candidate.delta - expected))) if candidate.delta.size else 0.0,
                diagnostics=candidate.diagnostics)


def rejected(candidate, expected_status):
    assert not candidate.accepted and candidate.delta is None
    assert candidate.diagnostics["status"] == expected_status, candidate.diagnostics
    json.dumps(candidate.diagnostics, allow_nan=False)
    return dict(no_delta_exposed=True, diagnostics=candidate.diagnostics)


def objective(delta, h1, target, ridge):
    return float(0.5 * np.sum((delta @ h1 - target) ** 2) + 0.5 * ridge * np.sum(delta ** 2))


def qualify():
    started = time.perf_counter()
    cases = []
    h0 = np.array([[1., 2.], [0., 0.], [0., 0.]])
    h1 = np.array([[1., 2.], [2., 4.], [0., 0.]])
    target = np.array([[4., 8.], [-2., -4.]])
    copies = [x.copy() for x in (h0, h1, target)]
    hard = hard_edit(h0, h1, target)
    expected = np.array([[0., 2., 0.], [0., -1., 0.]])
    detail = accepted(hard, expected)
    assert hard.diagnostics["old_anchor_rank"]["rank"] == 1
    assert hard.diagnostics["projected_new_rank"]["rank"] == 1
    perturb = np.array([[0., 0., 3.], [0., 0., -2.]])
    np.testing.assert_array_equal(perturb @ h0, np.zeros((2, 2)))
    np.testing.assert_array_equal(perturb @ h1, np.zeros((2, 2)))
    norm_gap = float(np.sum((hard.delta + perturb) ** 2) - np.sum(hard.delta ** 2))
    assert abs(norm_gap - 13.) < 1e-12
    for actual, before in zip((h0, h1, target), copies):
        np.testing.assert_array_equal(actual, before)
    cases.append(dict(name="feasible_rank_deficient_minimum_norm", proof="New second column is twice the first; free third coordinate increases squared norm by 13.",
                      squared_norm_gap=norm_gap, inputs_unchanged=True, result=detail))

    bad = target.copy()
    bad[0, 1] = 9.
    cases.append(dict(name="incompatible_dependent_new_columns",
                      proof="The same input relation requires R[:,1] = 2*R[:,0]; 9 != 8.",
                      result=rejected(hard_edit(h0, h1, bad), "rejected_infeasible_new_constraints")))

    full = np.eye(3)
    zero_hard = accepted(hard_edit(full, h1, np.zeros_like(target)), np.zeros((2, 3)))
    conflict = rejected(hard_edit(full, h1, target), "rejected_infeasible_new_constraints")
    zero_soft_candidate = ridge_edit(full, h1, target, 2.)
    zero_soft = accepted(zero_soft_candidate, np.zeros((2, 3)))
    assert zero_soft_candidate.diagnostics["objective"]["total"] == 50.
    cases.append(dict(name="full_old_span", proof="P=0, so only delta=0 is admissible; half squared target norm is 50.",
                      zero_hard=zero_hard, conflict=conflict, soft=zero_soft))

    empty = np.empty((3, 0))
    diagonal = np.array([[1., 0.], [0., 2.], [0., 0.]])
    r = np.array([[3., 4.]])
    no_anchor_hard = accepted(hard_edit(empty, diagonal, r), np.array([[3., 2., 0.]]))
    soft = ridge_edit(empty, diagonal, r, 2.)
    no_anchor_soft = accepted(soft, np.array([[1., 4./3., 0.]]))
    np.testing.assert_allclose(soft.diagnostics["objective"]["total"], 17./3., atol=1e-14)
    cases.append(dict(name="no_anchors_closed_form",
                      proof="Coordinate gains s/(s^2+2) give [1,4/3,0]; objective = 17/3.",
                      hard=no_anchor_hard, soft=no_anchor_soft))

    tolerance = Tolerances(rank_rtol=1e-8)
    empty2 = np.empty((2, 0))
    tiny_target = np.array([[0., 1.]])
    below = np.diag([1., 0.5e-8])
    above = np.diag([1., 2e-8])
    below_result = rejected(hard_edit(empty2, below, tiny_target, tolerances=tolerance),
                            "rejected_infeasible_new_constraints")
    above_result = accepted(hard_edit(empty2, above, tiny_target, tolerances=tolerance),
                            np.array([[0., 5e7]]))
    assert below_result["diagnostics"]["projected_new_rank"]["rank"] == 1
    assert above_result["diagnostics"]["projected_new_rank"]["rank"] == 2
    smooth = ridge_edit(empty2, below, tiny_target, 1e-18, tolerances=tolerance)
    exact_smooth = np.array([[0., 0.5e-8 / ((0.5e-8)**2 + 1e-18)]])
    smooth_result = accepted(smooth, exact_smooth, atol=2e-7)
    assert smooth.diagnostics["projected_new_rank"]["rank"] == 1
    assert not smooth.diagnostics["new_singular_value_truncation"]
    cases.append(dict(name="new_rank_threshold_and_smooth_ridge",
                      proof="The hard cutoff changes numerical feasibility; positive ridge still uses the small nonzero singular direction.",
                      below=below_result, above=above_result, smooth=smooth_result))

    near_old = np.diag([1., 0.5e-8])
    edit_e2 = np.array([[0.], [1.]])
    unsafe = hard_edit(near_old, edit_e2, np.ones((1, 1)), tolerances=tolerance)
    result = rejected(unsafe, "rejected_original_anchor_preservation")
    assert unsafe.diagnostics["old_anchor_rank"]["rank"] == 1
    np.testing.assert_allclose(unsafe.diagnostics["actual_anchor_change"]["frobenius"], 0.5e-8, atol=1e-22)
    cases.append(dict(name="discarded_old_direction_cannot_bypass_original_anchor_gate",
                      proof="Truncating old singular value 5e-9 would allow delta=e2, but its actual old-anchor change exceeds 1e-10.",
                      result=result))

    column = np.array([[1.], [2.], [-3.]])
    cancellation = hard_edit(column, 3.*column, np.ones((1, 1)))
    result = rejected(cancellation, "rejected_infeasible_new_constraints")
    assert cancellation.diagnostics["projected_new_rank"]["rank"] == 0
    cases.append(dict(name="projector_cancellation_does_not_create_capacity",
                      proof="H1=3H0 lies entirely in the old span; reference-scale cutoff rejects roundoff-created directions.",
                      result=result))

    q = np.array([[1.], [1.], [0.]]) / np.sqrt(2.)
    basis = np.array([[1./np.sqrt(2.), 0.], [-1./np.sqrt(2.), 0.], [0., 1.]])
    new = np.array([[2., 0., 1.], [0., 1., 3.], [1., 2., -1.]])
    r = np.array([[2., 1., -1.], [-1., 0., 2.]])
    lam = 0.7
    reduced = basis.T @ new
    matrix = reduced @ reduced.T + lam * np.eye(2)
    oracle = np.linalg.solve(matrix, reduced @ r.T).T @ basis.T
    smooth = ridge_edit(q, new, r, lam)
    smooth_result = accepted(smooth, oracle)
    perturb_reduced = np.array([[0.1, -0.2], [-0.3, 0.15]])
    perturb = perturb_reduced @ basis.T
    observed_gap = objective(smooth.delta + perturb, new, r, lam) - objective(smooth.delta, new, r, lam)
    exact_gap = float(0.5 * np.sum((perturb_reduced @ matrix) * perturb_reduced))
    np.testing.assert_allclose(observed_gap, exact_gap, atol=3e-14)
    np.testing.assert_allclose(objective(smooth.delta, new, r, lam), smooth.diagnostics["objective"]["total"], atol=3e-14)
    cases.append(dict(name="constrained_ridge_reduced_analytic_solution",
                      proof="Known orthonormal old complement reduces to a direct 2x2 positive-definite solve; feasible perturbation gap equals 0.5 tr(D(VV^T+lambda I)D^T).",
                      objective_gap=observed_gap, analytic_gap=exact_gap, result=smooth_result))

    old_aug = np.array([[1.], [1.]], dtype=np.float32)
    new_aug = np.array([[2.], [1.]], dtype=np.float32)
    bias = hard_edit(old_aug, new_aug, np.array([[3.]], dtype=np.float32), bias_mode="last_row_one")
    bias_result = accepted(bias, np.array([[3., -3.]]))
    assert bias.diagnostics["input_dtypes"]["old_keys"] == "float32"
    cases.append(dict(name="explicit_augmented_bias_and_fp64_contract",
                      proof="delta_w+delta_b=0 and 2 delta_w+delta_b=3 imply [3,-3]. Bias is an ordinary penalized coordinate.",
                      result=bias_result))

    invalid = [
        ("feature_dimension", lambda: hard_edit(np.zeros((2, 1)), np.zeros((3, 1)), np.zeros((1, 1)))),
        ("target_columns", lambda: hard_edit(np.empty((2, 0)), np.ones((2, 1)), np.ones((1, 2)))),
        ("nonfinite_input", lambda: hard_edit(np.empty((2, 0)), np.array([[np.nan], [0.]]), np.ones((1, 1)))),
        ("complex_input", lambda: hard_edit(np.empty((2, 0)), np.ones((2, 1), dtype=complex), np.ones((1, 1)))),
        ("invalid_bias_row", lambda: hard_edit(np.zeros((2, 1)), np.ones((2, 1)), np.ones((1, 1)), bias_mode="last_row_one")),
        ("nonpositive_ridge", lambda: ridge_edit(np.empty((2, 0)), np.ones((2, 1)), np.ones((1, 1)), 0.)),
    ]
    validation = []
    for name, action in invalid:
        try:
            action()
        except ValueError as error:
            validation.append(dict(case=name, raised=type(error).__name__, message=str(error)))
        else:
            raise AssertionError("Invalid input was accepted: " + name)
    cases.append(dict(name="public_input_contract_rejections", results=validation))

    overflow = hard_edit(np.empty((1, 0)), np.array([[1.7e308, 1.7e308]]), np.ones((1, 2)))
    cases.append(dict(name="finite_inputs_with_unrepresentable_intermediate",
                      proof="The projected singular value exceeds float64 range; no usable delta is returned.",
                      result=rejected(overflow, "rejected_numerical_failure")))

    source = Path(__file__).with_name("anchored_edit.py")
    theory = Path(__file__).resolve().parents[4] / "research/hcsn_rsi_stem_20261227/OPERATOR_AND_EDITING_THEORY_ZH.md"
    return dict(schema="hepta.hcsn.anchored-linear-edit-synthetic-qualification.v1",
                source_sha256=sha(source), qualification_source_sha256=sha(__file__),
                theory=dict(path=str(theory), sha256=sha(theory), section=6),
                all_passed=True, case_groups=len(cases), cases=cases,
                numpy_version=np.__version__, python_version=sys.version.split()[0],
                compute_dtype="float64", device="cpu", elapsed_seconds=time.perf_counter()-started,
                real_model_weights_read_or_changed=False, real_records_or_test_read=False,
                model_quality_or_bp_replacement_established=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=str(Path(__file__).with_name("qualification.json")))
    args = parser.parse_args()
    result = qualify()
    path = Path(args.output)
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    print(json.dumps(dict(output=str(path), sha256=sha(path), all_passed=result["all_passed"],
                          case_groups=result["case_groups"], seconds=result["elapsed_seconds"])))
