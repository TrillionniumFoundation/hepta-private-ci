"""Independent finite toy oracles and stop-rule checks; no actual head or model."""

import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np

from refinement import correction_operator, protection_metrics, refine_rows


def main():
    root = Path(__file__).resolve().parent
    records = []
    rng = np.random.default_rng(20261220)
    p, error = rng.normal(size=(3, 7)), rng.normal(size=(3, 2))
    operator, metadata = correction_operator(p)
    delta = operator @ error
    kkt = np.block([[np.eye(7), p.T], [p, np.zeros((3, 3))]])
    independent = np.linalg.solve(kkt, np.vstack([np.zeros((7, 2)), -error]))[:7]
    np.testing.assert_allclose(delta, independent, atol=2e-14, rtol=2e-13)
    np.testing.assert_allclose(p @ delta, -error, atol=2e-14, rtol=2e-13)
    null_perturbation = (np.eye(7) - p.T @ np.linalg.solve(p @ p.T, p)) @ rng.normal(size=(7, 2))
    assert np.sum((delta + null_perturbation) ** 2) >= np.sum(delta ** 2)
    records.append({"case": "independent_original_coordinate_KKT_and_minimum_norm",
                    "max_update_error": float(np.abs(delta - independent).max()), "rank": metadata["rank"]})

    gate = {"top1_changes": 0, "max_logit_drift": 1e-5, "max_abs_nll_change": 2e-5}
    protected = np.array([[1., 0., 0.], [0., 1., 0.]], dtype=np.float32)
    weights = np.array([[2., 2., 0.], [0., 0., 0.], [-1., -1., 0.], [.5, .5, .25]], dtype=np.float32)
    writable, labels = np.array([1]), np.array([0, 0])
    parent, initial = weights[writable].copy(), np.array([[.25, -.5, 3.]], dtype=np.float32)
    original_initial = initial.copy()
    parent_logits = protected @ weights.T
    calls = []
    def observe(rows):
        candidate = weights.copy()
        candidate[writable] = rows
        output = protected @ candidate.T
        calls.append(output.shape)
        return output
    result = refine_rows(protected, parent, initial, writable, parent_logits, labels, observe, gate)
    assert result["status"] == "corrected_fit_passed" and result["correction_attempts"] == 1
    np.testing.assert_array_equal(result["selected_rows"], [[0., 0., 3.]])
    np.testing.assert_array_equal(initial, original_initial)
    assert calls == [(2, 4), (2, 4)]
    assert result["attempts"][0]["ordinary_F64_error_identity_max_residual"] == 0
    records.append({"case": "F32_dyadic_one_step_correction_preserves_null_direction_and_inputs",
                    "head_observations": len(calls), "selected_null_coordinate": 3.0})
    old = (initial - parent).astype(np.float64).T
    added = result["selected_rows"].astype(np.float64).T - initial.astype(np.float64).T
    energy_change = result["states"][-1]["stored_parent_increment_energy"] - result["states"][0]["stored_parent_increment_energy"]
    np.testing.assert_allclose(energy_change, np.sum(old * added) + np.sum(added ** 2) / 2, atol=1e-15)
    records.append({"case": "stored_energy_change_identity", "energy_change": energy_change})

    deficient = np.array([[1., 0.], [1., 0.]], dtype=np.float32)
    def deficient_observe(rows):
        return np.column_stack([np.zeros(2), (deficient @ rows.T)[:, 0], np.zeros(2)]).astype(np.float32)
    result = refine_rows(deficient, np.zeros((1, 2), np.float32), np.array([[1., 0.]], np.float32),
        np.array([1]), np.zeros((2, 3), np.float32), np.array([0, 0]), deficient_observe, gate)
    assert result["status"] == "rank_refused" and result["correction_attempts"] == 0
    records.append({"case": "rank_refusal_without_jitter_or_hidden_repair", "rank": result["factorization"]["rank"]})

    # Deliberately inaccurate observation callbacks isolate stop rules. They
    # are not advertised as realistic F32 GEMMs or evidence about the checkpoint.
    def scalar_run(scale, tolerance):
        callbacks = []
        def callback(rows):
            callbacks.append(float(rows[0, 0]))
            return np.array([[0., scale * float(rows[0, 0])]], dtype=np.float32)
        selected_gate = {"top1_changes": 0, "max_logit_drift": tolerance, "max_abs_nll_change": 10.0}
        value = refine_rows(np.ones((1, 1), np.float32), np.zeros((1, 1), np.float32),
            np.ones((1, 1), np.float32), np.array([1]), np.zeros((1, 2), np.float32),
            np.array([0]), callback, selected_gate)
        return value, callbacks
    result, calls = scalar_run(2e-8, 1e-10)
    assert result["status"] == "rounding_stagnation" and calls == [1.0]
    records.append({"case": "rounding_stagnation_is_not_success", "status": result["status"], "observations": len(calls)})
    alternating = np.array([[128., -128.] * 4], dtype=np.float32)
    parent_row = np.ones((1, 8), dtype=np.float32)
    initial_row = parent_row.copy()
    initial_row[0, 0] = np.float32(1. + 2. ** -23)
    def paired_F32_dot(row):
        products = alternating[0] * row
        pairs = products[::2] + products[1::2]
        return np.float32(np.float32(pairs[0] + pairs[1]) + np.float32(pairs[2] + pairs[3]))
    def paired_F32_observer(rows):
        return np.array([[0., paired_F32_dot(rows[0])]], dtype=np.float32)
    reference = paired_F32_observer(parent_row)
    observed = paired_F32_observer(initial_row)
    assert reference[0, 1] == 0 and observed[0, 1] == np.float32(2. ** -16)
    result = refine_rows(alternating, parent_row, initial_row, np.array([1]), reference,
        np.array([0]), paired_F32_observer, gate)
    assert result["factorization"]["full_row_rank"] and result["status"] == "rounding_stagnation"
    assert not result["selected_fit_passed"]
    np.testing.assert_array_equal(result["selected_rows"].view(np.uint32), initial_row.view(np.uint32))
    np.testing.assert_allclose(np.abs(result["attempts"][0]["continuous_delta"]), 2. ** -26, rtol=1e-13, atol=0)
    records.append({"case": "analytic_full_rank_F32_stagnation_despite_feasible_parent",
        "initial_error": float(observed[0, 1]), "absolute_continuous_correction": 2. ** -26,
        "status": result["status"], "scope": "fixed paired F32 toy reduction, not the actual Torch head"})
    result, calls = scalar_run(2.0, 1e-5)
    assert result["status"] == "repeated_stored_state" and calls == [1.0, -1.0]
    assert result["selected_step"] == 1 and result["correction_attempts"] == 2
    records.append({"case": "cycle_stops_at_last_observed_state_without_best_iterate_search", "observed_rows": calls})
    result, calls = scalar_run(.5, 1e-5)
    assert result["status"] == "attempt_limit" and result["correction_attempts"] == 4 and len(calls) == 5
    records.append({"case": "four_fixed_attempt_limit", "observed_rows": calls, "fit_passed": result["selected_fit_passed"]})

    p = rng.normal(size=(3, 6)).astype(np.float32)
    weights = rng.normal(size=(7, 6)).astype(np.float32)
    columns = np.array([1, 5])
    parent = weights[columns].copy()
    initial = (parent.astype(np.float64) + rng.normal(size=parent.shape) * .01).astype(np.float32)
    reference = p @ weights.T
    labels = reference.argmax(1)
    def actual_toy_float32(rows):
        candidate = weights.copy()
        candidate[columns] = rows
        return p @ candidate.T
    result = refine_rows(p, parent, initial, columns, reference, labels, actual_toy_float32, gate)
    identity_error = max((a.get("ordinary_F64_error_identity_max_residual", 0.0) for a in result["attempts"]), default=0.0)
    assert identity_error < 1e-12 and result["head_observations_excluding_parent"] <= 5
    records.append({"case": "small_real_F32_numpy_GEMM_error_identity", "identity_error": identity_error,
                    "status": result["status"], "scope": "synthetic 3 by 6 by 7 arrays, not the actual head kernel"})

    refusals = 0
    for callback in [lambda rows: np.full((3, 7), np.nan, np.float32), lambda rows: np.zeros((3, 2), np.float32)]:
        try:
            refine_rows(p, parent, initial, columns, reference, labels, callback, gate)
        except ValueError:
            refusals += 1
        else:
            raise AssertionError("invalid/full-vocabulary-shortcut observation accepted")
    records.append({"case": "nonfinite_and_reduced_vocabulary_observer_refused", "count": refusals})
    old, new = rng.normal(size=(65, 11)), rng.normal(size=(65, 11))
    labels = rng.integers(0, 11, size=65)
    def independent_logp(value):
        centered = value - value.max(1, keepdims=True)
        return centered - np.log(np.exp(centered).sum(1, keepdims=True))
    lp, lq = independent_logp(old), independent_logp(new)
    measured = protection_metrics(old, new, labels, np.array([1, 5]))
    np.testing.assert_allclose(measured["nll_changes"], lp[np.arange(65), labels] - lq[np.arange(65), labels], atol=1e-14)
    np.testing.assert_allclose(measured["forward_kl"], np.sum(np.exp(lp) * (lp - lq), axis=1), atol=1e-14)
    np.testing.assert_allclose(measured["parent_mean_nll"], -lp[np.arange(65), labels].mean(), atol=1e-14)
    assert measured["top1_changes"] == np.count_nonzero(old.argmax(1) != new.argmax(1))
    records.append({"case": "row_streaming_full_vocabulary_metric_equivalence", "rows": 65, "vocabulary": 11,
                    "row_block": measured["metric_row_block"]})
    view = np.zeros((16, 128, 128), np.float32)[:, -1, :]
    assert list(view.shape) == [16, 128] and [x // view.itemsize for x in view.strides] == [16384, 1]
    records.append({"case": "declared_last_position_view_stride", "stride_in_elements": [16384, 1], "actual_torch_layout_not_executed": True})
    spec = importlib.util.spec_from_file_location("stored_head_runner_import_review", root / "run_model_experiment.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert "torch" not in sys.modules and "transformers" not in sys.modules
    records.append({"case": "import_has_no_torch_checkpoint_or_model_execution", "torch_imported": False})
    result = {"schema": "pft.stored-head-refinement-finite-toy-check.v1", "passed": True,
        "seed": 20261220, "records": records, "record_count": len(records),
        "source_sha256": {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
            for name in ["refinement.py", "run_model_experiment.py", "check_stored_head_refinement.py", "PROTOCOL.json"]},
        "actual_checkpoint_loads": 0, "actual_stored_head_calls": 0, "actual_model_forward_calls": 0,
        "scope": "Finite toy arrays, independent dense KKT and synthetic failure callbacks only"}
    (root / "TOY_CHECK_RESULTS.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"passed": True, "records": len(records), "actual_head_or_model_calls": 0}))


if __name__ == "__main__":
    main()
