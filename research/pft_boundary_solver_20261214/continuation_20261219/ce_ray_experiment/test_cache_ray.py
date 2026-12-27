"""Synthetic integration tests only; this is not a real-cache quality result."""

import argparse
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from run_cache_ray import (HERE, analyze, direct_proposal, execute, logsumexp_rows,
                           make_objective, panel_metrics, quadratic_matrix,
                           read_parent_rows, ridge_parameter, validated_arrays)


def fixture():
    protocol = json.loads((HERE / "PROTOCOL.json").read_text(encoding="utf-8"))
    protocol["dimensions"] = {"training_rows": 9, "protected_training_rows": 3,
        "features": 2, "writable_classes": 2, "vocabulary": 3,
        "adaptation_calibration_rows": 5, "protection_calibration_rows": 2}
    hidden = np.tile([1.0, 0.0], (9, 1))
    logits = np.tile([0.0, -2.0, -1.0], (9, 1))
    labels = np.array([0] + [1] * 8, dtype=np.int64)
    classes = np.array([0, 1], dtype=np.int64)
    logz = logsumexp_rows(logits)
    residual = np.exp(logits[:, classes] - logz[:, None])
    residual[np.arange(9), labels] -= 1.0
    training = {"hidden": hidden, "protected_hidden": np.zeros((3, 2)),
        "class_logits": logits[:, classes], "rest_logsumexp": logits[:, 2],
        "maximum_logits": logits.max(axis=1), "own_logits": logits[np.arange(9), labels],
        "parent_nll": logz - logits[np.arange(9), labels],
        "parent_gradient": hidden.T @ residual / 9, "classes": classes, "labels": labels}
    calibration = {"adaptation_hidden": np.tile([1.0, 0.2], (5, 1)),
        "adaptation_logits": np.tile([1.0, 0.8, -5.0], (5, 1)),
        "protection_hidden": np.tile([1.0, 0.0], (2, 1)),
        "protection_logits": np.tile([1.0, 0.8, -5.0], (2, 1))}
    candidate = {"delta": np.array([[0.0, 3.0], [0.0, 0.0]]), "classes": classes.copy()}
    return training, calibration, candidate, protocol


class CacheRayTest(unittest.TestCase):
    def test_active_constraint_and_uneven_empty_owner_shards(self):
        training, calibration, candidate, protocol = fixture()
        report, artifact = analyze(training, calibration, candidate, protocol)
        alpha = report["arms"]["constrained"]["alpha"]
        self.assertAlmostEqual(alpha, (0.2 - protocol["tau"]) / 3.0, places=14)
        self.assertFalse(report["arms"]["alpha1"]["inside_numeric_preservation_interval"])
        self.assertTrue(report["arms"]["constrained"]["inside_numeric_preservation_interval"])
        self.assertEqual(report["arms"]["alpha1"]["panels"]["protection"]["top1_changes"], 2)
        self.assertEqual(report["arms"]["constrained"]["panels"]["protection"]["top1_changes"], 0)
        self.assertLess(report["arms"]["constrained"]["training_ce"], report["arms"]["alpha0"]["training_ce"])
        self.assertLessEqual(report["parent_oracle"]["maximum_per_example_nll_error"], 1e-10)
        objective = make_objective(training, candidate["delta"], protocol, 8)
        self.assertEqual([cell.m for cell in objective.cells], [1, 1, 1, 0, 0, 0, 0, 0])
        self.assertEqual([item["owners"] for item in report["partitions"]], [1, 2, 4, 8])
        np.testing.assert_allclose(artifact["delta"], alpha * candidate["delta"], rtol=0, atol=0)
        json.dumps(report, allow_nan=False)

    def test_full_vocabulary_kl_matches_independent_softmax(self):
        training, calibration, candidate, _ = fixture()
        z = calibration["adaptation_logits"]
        delta = 0.031 * candidate["delta"]
        changed = z.copy()
        changed[:, training["classes"]] += calibration["adaptation_hidden"] @ delta
        p0 = np.exp(z - logsumexp_rows(z)[:, None])
        p1 = np.exp(changed - logsumexp_rows(changed)[:, None])
        metrics = panel_metrics(calibration["adaptation_hidden"], z, delta, training["classes"])
        self.assertAlmostEqual(metrics["kl_parent_to_candidate_mean"], float(np.sum(p0 * np.log(p0 / p1), axis=1).mean()), places=14)
        self.assertAlmostEqual(metrics["kl_candidate_to_parent_mean"], float(np.sum(p1 * np.log(p1 / p0), axis=1).mean()), places=14)
        nll_delta = -np.log(p1) + np.log(p0)
        self.assertAlmostEqual(metrics["maximum_possible_target_nll_change"], float(np.max(np.abs(nll_delta))), places=14)
        self.assertIsNone(metrics["target_nll"])

    def test_direct_q_proposal_and_ray_vs_writable_gap(self):
        training, calibration, selected, protocol = fixture()
        candidate, construction = direct_proposal(training, calibration, selected, protocol)
        q = quadratic_matrix(training, ridge_parameter(training, protocol["rho"]), protocol["beta"])
        np.testing.assert_allclose(q @ candidate["delta"], -training["parent_gradient"], rtol=1e-14, atol=1e-14)
        self.assertFalse(construction["is_newton_direction"])
        report, _ = analyze(training, calibration, candidate, protocol)
        self.assertEqual(report["partitions"][0]["gap_upper_diagnostic"], 0.0)
        self.assertGreater(report["arms"]["constrained"]["unconstrained_writable_head_gap"]["gap_upper_diagnostic"], 1.0)
        self.assertEqual(report["gap_reference"]["parameter_shape"], [2, 2])
        self.assertFalse(report["arms"]["alpha1"]["inside_numeric_preservation_interval"])

    def test_actual_writer_rounding_is_float64_add_then_float32(self):
        training, calibration, candidate, protocol = fixture()
        parent_rows = np.array([[0.3, -7.0], [1e10, 0.33]], dtype=np.float32)
        report, artifact = analyze(training, calibration, candidate, protocol, parent_rows=parent_rows)
        expected_rows = np.asarray(parent_rows.astype(np.float64) + artifact["delta"].T, dtype=np.float32)
        expected_delta = (expected_rows.astype(np.float64) - parent_rows.astype(np.float64)).T
        self.assertEqual(artifact["installed_rows"].dtype, np.dtype("float32"))
        self.assertEqual(artifact["installed_rows"].tobytes(), expected_rows.tobytes())
        np.testing.assert_array_equal(artifact["installed_delta"], expected_delta)
        self.assertFalse(report["installation_diagnostic"]["model_installation_performed"])
        self.assertFalse(report["installation_diagnostic"]["complete_forward_guarantee"])
        self.assertGreater(report["installation_diagnostic"]["maximum_parameter_rounding_error"], 0)

    def test_infeasible_interval_keeps_failure_without_relaxation(self):
        training, calibration, candidate, protocol = fixture()
        protocol["tau"] = 100.0
        report, artifact = analyze(training, calibration, candidate, protocol)
        self.assertFalse(report["preservation"]["feasible"])
        self.assertFalse(report["numerical_solve_completed"])
        self.assertIsNone(artifact)
        self.assertIn("no relaxation", report["failure"])

    def test_schema_class_order_and_gradient_oracle_rejections(self):
        training, calibration, candidate, protocol = fixture()
        with self.assertRaisesRegex(ValueError, "unexpected CALIBRATION keys"):
            validated_arrays(training, dict(calibration, final_logits=np.zeros((1, 3))), candidate, protocol["dimensions"])
        with self.assertRaisesRegex(ValueError, "class order mismatch"):
            validated_arrays(training, calibration, dict(candidate, classes=candidate["classes"][::-1]), protocol["dimensions"])
        changed = dict(training, parent_gradient=training["parent_gradient"] + 8e-11)
        self.assertLess(float(np.max(np.abs(changed["parent_gradient"] - training["parent_gradient"]))), 1e-10)
        with self.assertRaisesRegex(ValueError, "saved parent gradient"):
            analyze(changed, calibration, candidate, protocol)

    def test_sha_rejection_persists_started_and_failed_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "not_the_pinned_training.npz"
            source.write_bytes(b"synthetic wrong bytes, deliberately not a real cache")
            output = root / "output"
            args = argparse.Namespace(training_cache=str(source), calibration_cache=str(source),
                direction=str(source), parent_model=None, out=str(output))
            with self.assertRaisesRegex(ValueError, "SHA256 mismatch"):
                execute(args)
            self.assertTrue((output / "STARTED.json").is_file())
            self.assertTrue((output / "FAILED.json").is_file())
            self.assertFalse((output / "RESULT.json").exists())

    def test_parent_head_reader_bounds_and_symlink_rejection(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            matrix = np.arange(6, dtype="<f4").reshape(3, 2)
            header = json.dumps({"embed_out.weight": {"dtype": "F32", "shape": [3, 2], "data_offsets": [0, 24]}}).encode()
            path = root / "parent.safetensors"
            path.write_bytes(len(header).to_bytes(8, "little") + header + matrix.tobytes())
            np.testing.assert_array_equal(read_parent_rows(path, [0, 2], 3, 2), matrix[[0, 2]])
            with self.assertRaisesRegex(ValueError, "head schema"):
                read_parent_rows(path, [0, 2], 3, 3)
            alias = root / "symlink.safetensors"
            alias.symlink_to(path)
            with self.assertRaisesRegex(ValueError, "symlink"):
                read_parent_rows(alias, [0, 2], 3, 2)
            path.write_bytes(path.read_bytes()[:-1])
            with self.assertRaisesRegex(ValueError, "outside file"):
                read_parent_rows(path, [0, 2], 3, 2)

    def test_per_example_nll_errors_cannot_cancel_in_the_mean(self):
        training, calibration, candidate, protocol = fixture()
        changed = dict(training, parent_nll=training["parent_nll"].copy())
        changed["parent_nll"][0] += 1e-5
        changed["parent_nll"][1] -= 1e-5
        self.assertLess(abs(float(changed["parent_nll"].mean() - training["parent_nll"].mean())), 1e-12)
        with self.assertRaisesRegex(ValueError, "per-example parent NLL"):
            analyze(changed, calibration, candidate, protocol)
        with self.assertRaisesRegex(ValueError, "per-example parent NLL"):
            direct_proposal(changed, calibration, candidate, protocol)

    def test_f16_storage_lifts_exactly_to_f32_and_rejects_bad_offsets(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "parent_f16.safetensors"
            smallest = np.nextafter(np.float16(0), np.float16(1))
            matrix = np.array([[0.0, -0.0], [smallest, -smallest],
                               [np.finfo(np.float16).max, np.finfo(np.float16).tiny]], dtype="<f2")
            header = json.dumps({"embed_out.weight": {"dtype": "F16", "shape": [3, 2], "data_offsets": [0, 12]}}).encode()
            blob = len(header).to_bytes(8, "little") + header + matrix.tobytes()
            path.write_bytes(blob)
            actual = read_parent_rows(path, [0, 1, 2], 3, 2)
            expected = np.array([[0x00000000, 0x80000000], [0x33800000, 0xB3800000],
                                 [0x477FE000, 0x38800000]], dtype=np.uint32).view(np.float32)
            self.assertEqual(actual.dtype, np.dtype("float32"))
            self.assertEqual(actual.tobytes(), expected.tobytes())
            self.assertTrue(np.signbit(actual[0, 1]))
            self.assertEqual(float(actual[1, 0]), 2.0 ** -24)
            self.assertEqual(float(actual[2, 0]), 65504.0)
            path.write_bytes(blob[:-1])
            with self.assertRaisesRegex(ValueError, "outside file"):
                read_parent_rows(path, [0, 1, 2], 3, 2)
            bad = json.dumps({"embed_out.weight": {"dtype": "F16", "shape": [3, 2], "data_offsets": [0, 24]}}).encode()
            path.write_bytes(len(bad).to_bytes(8, "little") + bad + bytes(24))
            with self.assertRaisesRegex(ValueError, "outside file"):
                read_parent_rows(path, [0, 1, 2], 3, 2)


if __name__ == "__main__":
    unittest.main()

