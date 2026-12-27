"""Independent small full-vocabulary cases; no real cache or model is read."""

import json
from pathlib import Path
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

import refine_cache as subject
from refine_cache import HERE, optimality_state, final_installation, refine
from preservation_projection import PreservationRows, metric_project


def fixture(active=False):
    protocol = json.loads((HERE / "PROTOCOL.json").read_text())
    if active:
        h = np.ones((4, 1))
        protected = np.zeros((2, 1))
        z = np.tile([0.0, -2.0, -5.0], (4, 1))
        labels = np.ones(4, dtype=np.int64)
        classes = np.array([1], dtype=np.int64)
        r = np.ones((1, 1))
        panel = np.array([[1.0, 0.8, -5.0]])
    else:
        h = np.array([[1.0, 0.0], [0.0, 1.0], [1.0, 1.0], [1.0, -1.0], [0.5, 0.2], [0.1, -0.3]])
        protected = np.array([[1.0, 0.0], [-1.0, 0.0], [0.0, 1.0], [0.0, -1.0]])
        z = np.tile([0.0, -0.2, -2.0], (len(h), 1))
        labels = np.array([0, 1, 1, 1, 0, 1], dtype=np.int64)
        classes = np.array([0, 1], dtype=np.int64)
        r = np.eye(2)
        panel = np.array([[10.0, 0.0, -4.0], [0.0, 10.0, -4.0]])
    logz = np.log(np.exp(z).sum(axis=1))
    residual = np.exp(z[:, classes] - logz[:, None])
    residual[np.arange(len(h)), np.searchsorted(classes, labels)] -= 1
    outside = np.array([i for i in range(3) if i not in classes])
    train = {"hidden": h, "protected_hidden": protected, "class_logits": z[:, classes],
        "rest_logsumexp": np.log(np.exp(z[:, outside]).sum(axis=1)), "maximum_logits": z.max(axis=1),
        "own_logits": z[np.arange(len(h)), labels], "parent_nll": logz - z[np.arange(len(h)), labels],
        "parent_gradient": h.T @ residual / len(h), "classes": classes, "labels": labels}
    cal = {"adaptation_hidden": r.copy(), "adaptation_logits": panel.copy(),
           "protection_hidden": r.copy(), "protection_logits": panel.copy()}
    protocol["dimensions"] = {"training_rows": len(h), "protected_training_rows": len(protected),
        "features": h.shape[1], "writable_classes": len(classes), "vocabulary": 3,
        "adaptation_calibration_rows": len(r), "protection_calibration_rows": len(r)}
    initial = {"delta": np.zeros((h.shape[1], len(classes))), "classes": classes.copy()}
    return train, cal, initial, protocol, z


def independent_value_gradient(training, full_parent, delta, ridge, beta):
    changed = full_parent.copy()
    changed[:, training["classes"]] += training["hidden"] @ delta
    maximum = changed.max(axis=1)
    normalizer = maximum + np.log(np.exp(changed - maximum[:, None]).sum(axis=1))
    residual = np.exp(changed - normalizer[:, None])
    residual[np.arange(len(changed)), training["labels"]] -= 1
    protected = training["protected_hidden"]
    penalty = 0.5 * ridge * np.sum(delta * delta) + 0.5 * beta * np.sum((protected @ delta) ** 2) / len(protected)
    value = float(np.mean(normalizer - changed[np.arange(len(changed)), training["labels"]]) + penalty)
    gradient = training["hidden"].T @ residual[:, training["classes"]] / len(changed)
    gradient += ridge * delta + beta * protected.T @ (protected @ delta) / len(protected)
    return value, gradient


class MetricRefinementTest(unittest.TestCase):
    def test_interior_q_steps_reach_full_gap_without_projection(self):
        train, cal, initial, protocol, full = fixture()
        snapshots = []
        result, point = refine(train, cal, initial, protocol,
            state_sink=lambda index, arrays: snapshots.append({key: value.copy() for key, value in arrays.items()}))
        self.assertTrue(result["full_gap_target_met"])
        self.assertEqual(result["counters"]["structured_projection_calls"], 0)
        self.assertLessEqual(len(result["steps"]), 8)
        self.assertGreater(result["counters"]["proposal_Q_solve_calls"], 0)
        for state, arrays in zip(result["states"], snapshots):
            self.assertTrue(all(value.dtype == np.dtype("float64") for value in arrays.values()))
            independent, gradient = independent_value_gradient(train, full, arrays["E"], result["ridge"], protocol["beta"])
            self.assertAlmostEqual(independent, state["regularized_ce"], places=13)
            np.testing.assert_allclose(gradient, arrays["gradient"], atol=2e-15, rtol=2e-13)
            self.assertTrue(np.all(arrays["slacks"] >= 0))
        self.assertLess(result["states"][-1]["regularized_ce"], result["states"][0]["regularized_ce"])
        for step in result["steps"]:
            self.assertTrue(step["accepted"])
            self.assertLessEqual(step["accepted_ray_gap_diagnostic"], 1e-14)
        self.assertTrue(np.isfinite(point).all())

    def test_active_optimum_has_nonzero_raw_gradient_and_valid_dual_gap(self):
        train, cal, initial, protocol, full = fixture(active=True)
        result, point = refine(train, cal, initial, protocol)
        boundary = cal["protection_logits"][0, 0] - cal["protection_logits"][0, 1] - protocol["tau"]
        optimum = np.array([[boundary]])
        exact_value, exact_gradient = independent_value_gradient(train, full, optimum, result["ridge"], protocol["beta"])
        self.assertLess(float(exact_gradient[0, 0]), -0.5)
        self.assertTrue(result["full_gap_target_met"], result["status"])
        self.assertGreater(result["counters"]["structured_projection_calls"], 0)
        final = result["states"][-1]
        self.assertGreater(final["raw_objective_gradient_norm"], 0.5)
        self.assertEqual(final["optimality_bound_used"], "latest_projection_dual")
        self.assertGreater(final["optimality_bounds"]["zero_dual"]["gap_upper_diagnostic"], 1e4)
        self.assertLessEqual(point[0, 0], boundary)
        self.assertLessEqual(abs(point[0, 0] - boundary), 1e-8)
        actual, _ = independent_value_gradient(train, full, point, result["ridge"], protocol["beta"])
        self.assertLessEqual(actual - exact_value, final["full_constrained_writable_gap_diagnostic"] + 1e-12)

    def test_optimality_state_uses_current_gradient_slacks_and_rejects_infeasibility(self):
        train, cal, initial, protocol, full = fixture(active=True)
        ridge = subject.cache.ridge_parameter(train, protocol["rho"])
        q = subject.cache.quadratic_matrix(train, ridge, protocol["beta"])
        r = cal["protection_hidden"]
        rows = PreservationRows(cal["protection_logits"], train["classes"], margin=protocol["tau"])
        boundary = rows.bounds[0, 0]
        optimum = np.array([[boundary]])
        best_value, optimum_gradient = independent_value_gradient(train, full, optimum, ridge, protocol["beta"])
        mu = -optimum_gradient
        counts = {"full_objective_gradient_evaluations": 0, "CE_matrix_gap_helper_calls": 0}
        report, arrays = optimality_state(train, initial["delta"], q, r, rows, mu, ridge, protocol["beta"], counts)
        current_value, current_gradient = independent_value_gradient(train, full, initial["delta"], ridge, protocol["beta"])
        np.testing.assert_allclose(arrays["gradient"], current_gradient, atol=1e-15)
        self.assertGreater(arrays["slacks"][0, 0], 0.19)
        self.assertLessEqual(current_value - best_value, report["full_constrained_writable_gap_diagnostic"] + 1e-12)
        with self.assertRaisesRegex(ValueError, "negative actual slack"):
            optimality_state(train, optimum + 1e-5, q, r, rows, mu, ridge, protocol["beta"], counts)

    def test_unclosed_projection_retains_verified_ideal_state(self):
        train, cal, initial, protocol, _ = fixture(active=True)
        def stopped_projection(*args, **kwargs):
            kwargs["max_iterations"] = 0
            return metric_project(*args, **kwargs)
        with patch("refine_cache.metric_project", side_effect=stopped_projection):
            result, point = refine(train, cal, initial, protocol)
        self.assertFalse(result["full_gap_target_met"])
        self.assertEqual(result["status"], "projection_gap_not_closed")
        self.assertFalse(result["steps"][0]["accepted"])
        np.testing.assert_array_equal(point, initial["delta"])

    def test_final_f32_rounding_occurs_once_not_after_each_ideal_step(self):
        train, cal, initial, protocol, _ = fixture(active=True)
        parent = np.array([[1e8]], dtype=np.float32)
        ideal = np.array([[8.0]], dtype=np.float64)
        artifact, report = final_installation(train, cal, ideal, initial["classes"], parent, np.zeros((1, 1)), protocol)
        sequential = np.float32(1e8)
        for _ in range(8):
            sequential = np.float32(float(sequential) + 1.0)
        self.assertEqual(float(artifact["installed_rows"][0, 0]), 100000008.0)
        self.assertEqual(float(sequential), 100000000.0)
        self.assertEqual(float(artifact["installed_delta"][0, 0]), 8.0)
        self.assertEqual(report["parameter_update_rounding_operations"], 1)
        self.assertFalse(report["model_forward_performed"])
        self.assertFalse(report["actual_cached_feature_constraints_feasible"])
        self.assertIsNone(report["optimality_report"]["full_constrained_writable_gap_diagnostic"])

    def test_synthetic_admission_states_and_final_artifact_round_trip(self):
        train, cal, initial, protocol, _ = fixture()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bundle = root / "metric_refinement"
            bundle.mkdir()
            for name in subject.SOURCE_NAMES:
                if name == "PROTOCOL.json":
                    continue
                destination = bundle / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes((HERE / name).read_bytes())
            roles = {}
            parent = np.zeros((3, 2), dtype="<f2")
            header = json.dumps({"embed_out.weight": {"dtype": "F16", "shape": [3, 2],
                "data_offsets": [0, parent.nbytes]}}, separators=(",", ":")).encode()
            model = root / "parent.safetensors"
            model.write_bytes(struct.pack("<Q", len(header)) + header + parent.tobytes())
            roles["parent_model"] = model
            for role, arrays in (("training", train), ("calibration", cal),
                    ("initial", dict(initial, installed_rows=np.zeros(initial["delta"].T.shape, dtype=np.float32),
                                     installed_delta=initial["delta"].copy()))):
                roles[role] = root / (role + ".npz")
                np.savez_compressed(roles[role], **arrays)
            reference = {"protocol_id": protocol["reference_protocol_id"], "complete": True,
                "proposals": {"Q_parent_gradient": {
                    "candidate_artifact": {"sha256": subject.cache.sha(roles["initial"])},
                    "arms": {"constrained": {"unconstrained_writable_head_gap": {"gap_upper_diagnostic": 1.0}}}}},
                "cost": {"wall_seconds": 12.0, "scope": "synthetic prior computation, excluded from refinement"}}
            roles["reference_result"] = root / "reference.json"
            subject.cache.write_json(roles["reference_result"], reference)
            protocol["inputs"] = {role: {"sha256": subject.cache.sha(path), "file_bytes": path.stat().st_size}
                                  for role, path in roles.items()}
            subject.cache.write_json(bundle / "PROTOCOL.json", protocol)
            manifest = {"schema": "pft.metric-refinement.source-freeze.v1", "files": {
                name: subject.cache.sha(bundle / name) for name in subject.SOURCE_NAMES}}
            subject.cache.write_json(bundle / "SOURCE_FREEZE.json", manifest)
            args = SimpleNamespace(training_cache=str(roles["training"]), calibration_cache=str(roles["calibration"]),
                initial_candidate=str(roles["initial"]), parent_model=str(model), reference_result=str(roles["reference_result"]),
                source_manifest_sha256=subject.cache.sha(bundle / "SOURCE_FREEZE.json"), out=str(root / "output"))
            with patch.object(subject, "HERE", bundle):
                result = subject.execute(args)
            self.assertTrue(result["complete"])
            self.assertTrue(result["refinement"]["full_gap_target_met"])
            self.assertFalse(result["cost"]["initial_Q_direction_and_ray_cost_included"])
            self.assertEqual(result["cost"]["reference_cache_cost"], reference["cost"])
            self.assertFalse(result["final_data_loaded"])
            self.assertFalse(result["model_forward_performed"])
            self.assertTrue(result["candidate_artifact"]["exact_readback_verified"])
            self.assertTrue((Path(args.out) / "METRIC_REFINEMENT_RESULT.json").is_file())
            self.assertEqual(len(list(Path(args.out).glob("STATE_*.npz"))), len(result["refinement"]["states"]))
            with np.load(Path(args.out) / result["candidate_artifact"]["filename"], allow_pickle=False) as saved:
                self.assertEqual(saved["delta"].dtype, np.dtype("float64"))
                self.assertEqual(saved["installed_rows"].dtype, np.dtype("float32"))
                np.testing.assert_array_equal(saved["installed_delta"], saved["installed_rows"].astype(np.float64).T)


if __name__ == "__main__":
    unittest.main()

