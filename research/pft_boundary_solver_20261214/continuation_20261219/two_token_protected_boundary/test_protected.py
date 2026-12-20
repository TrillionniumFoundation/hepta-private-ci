"""New protected-system checks on synthetic arrays only, never the real H or P."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "two_token_boundary"))
from boundary_io import Writer
from protected_core import run_protected_boundary
from protected_math import assess_protection, construct
from run_protected import validate_counts
from test_support import MockGuard, MockIdentity, MockObserver, MockRows


def protocol():
    return json.loads((HERE / "PROTOCOL.json").read_text())


class ProtectedTests(unittest.TestCase):
    def exercise(self, root, **kwargs):
        p = protocol()
        identity = MockIdentity(large=kwargs.pop("large", False))
        observer = MockObserver(identity, **kwargs)
        output = Path(root) / "protected_boundary"
        output.mkdir()
        writer = Writer(output, Path(root), p["core_output_bytes"], p["maximum_file_bytes"])
        result, artifact = run_protected_boundary(identity, MockRows(identity), observer, MockGuard(identity),
            np.zeros((1, 128), dtype=np.int64), np.zeros((16, 128), dtype=np.int64),
            np.zeros(16, dtype=np.int64), p, writer)
        return result, artifact, identity, observer

    def test_direct_18_row_solution_matches_independent_SVD_projector_and_energy_identity(self):
        h = np.eye(128, dtype=np.float32)[:2]
        p = np.eye(128, dtype=np.float32)[2:18].copy()
        p[0, 0], p[1, 1] = 0.5, -0.25
        result, arrays = construct(h, p, np.zeros((300, 128), dtype=np.float32), [285, 0], protocol()["construction"])
        self.assertTrue(result["accepted"])
        self.assertEqual((result["linear_solves_started"], result["linear_solves_completed"]), (1, 1))
        np.testing.assert_array_equal(arrays["classes"], [0, 285])
        oracle = np.linalg.lstsq(arrays["A"], arrays["B"], rcond=1e-12)[0]
        np.testing.assert_allclose(arrays["proposal_delta"], oracle, rtol=2e-13, atol=2e-13)
        _, _, vt = np.linalg.svd(p.astype(np.float64), full_matrices=True)
        null_basis = vt[16:].T
        projector = null_basis @ null_basis.T
        reduced = np.linalg.lstsq(h.astype(np.float64) @ null_basis, arrays["C"], rcond=1e-12)[0]
        np.testing.assert_allclose(oracle, null_basis @ reduced, rtol=2e-13, atol=2e-13)
        np.testing.assert_allclose(projector @ oracle, oracle, rtol=2e-13, atol=2e-13)
        unprotected = np.linalg.lstsq(h.astype(np.float64), arrays["C"], rcond=1e-12)[0]
        difference = 0.5 * (np.sum(oracle * oracle) - np.sum(unprotected * unprotected))
        self.assertAlmostEqual(difference, 0.5 * np.sum((oracle - unprotected)**2), places=12)
        self.assertGreater(difference, 0)
        np.testing.assert_allclose(p @ oracle, 0, atol=2e-13)
        np.testing.assert_allclose(h @ oracle, arrays["C"], atol=2e-13)

    def test_redundant_protection_can_be_feasible_but_registered_full_row_gate_rejects(self):
        h = np.eye(128, dtype=np.float32)[:2]
        p = np.eye(128, dtype=np.float32)[2:18].copy()
        p[-1] = p[-2]
        result, arrays = construct(h, p, np.zeros((300, 128), dtype=np.float32), [285, 0], protocol()["construction"])
        self.assertFalse(result["accepted"])
        self.assertEqual(result["linear_solves_started"], 0)
        known_feasible = h.astype(np.float64).T @ arrays["C"]
        np.testing.assert_array_equal(arrays["A"] @ known_feasible, arrays["B"])
        self.assertFalse(result["constraint_rows_dropped"])

    def test_condition_gate_rejects_without_a_fallback_solve(self):
        h = np.eye(128, dtype=np.float32)[:2]
        p = np.eye(128, dtype=np.float32)[2:18].copy()
        p[-1] *= 1e-5
        result, _ = construct(h, p, np.zeros((300, 128), dtype=np.float32), [285, 0], protocol()["construction"])
        self.assertEqual((result["accepted"], result["reason"], result["linear_solves_started"]),
                         (False, "gram_condition_limit", 0))

    def test_full_vocabulary_drift_gate_does_not_only_inspect_writable_rows(self):
        before = np.zeros((16, 300), dtype=np.float32)
        before[:, 1] = 2
        after = before.copy()
        after[12, 17] = 3e-5
        result = assess_protection(before, after, np.ones(16, dtype=np.int64), 0, protocol()["protection"])
        self.assertEqual(result["maximum_drift_location"], {"row": 12, "token": 17})
        self.assertTrue(result["gates"]["protected_top1_preserved"])
        self.assertFalse(result["gates"]["protected_logit_drift_passed"] or result["protected_boundary_solved"])
        self.assertEqual(result["all_vocabulary_entries_compared"], 4800)

    def test_small_drift_does_not_replace_the_independent_top1_gate(self):
        before = np.zeros((16, 3), dtype=np.float32)
        before[:, 1] = 5e-6
        after = np.zeros_like(before)
        after[:, 0] = 1e-6
        result = assess_protection(before, after, np.zeros(16, dtype=np.int64), 0, protocol()["protection"])
        self.assertTrue(result["gates"]["protected_logit_drift_passed"])
        self.assertTrue(result["gates"]["protected_nll_consistency_passed"])
        self.assertFalse(result["gates"]["protected_top1_preserved"] or result["protected_boundary_solved"])

    def test_joint_success_counts_and_complete_16_row_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            result, artifact, identity, observer = self.exercise(directory)
            keys = ("complete", "protocol_completed", "target_boundary_solved", "protected_logit_drift_passed",
                    "protected_top1_preserved", "protected_nll_consistency_passed", "protected_boundary_solved",
                    "joint_boundary_solved", "parent_restored")
            self.assertTrue(all(result[key] for key in keys))
            self.assertEqual(result["generated_tokens"], [285, 0])
            counts = validate_counts(result, protocol())
            self.assertEqual((counts["ordinary_forwards"], counts["ordinary_prompts"], counts["ordinary_input_token_visits"]),
                             (6, 36, 4610))
            self.assertEqual(list(dict(observer.contexts))[:3], ["parent_prefix_1", "parent_prefix_2", "parent_protection"])
            self.assertEqual(len(result["candidate_protection_metrics"]["rows"]), 16)
            self.assertTrue(identity.check_parent())
            self.assertTrue(json.loads((Path(directory) / artifact["filename"]).read_text())["joint_boundary_solved"])

    def test_RN32_protection_failure_cannot_be_hidden_by_target_success_or_F64_equalities(self):
        with tempfile.TemporaryDirectory() as directory:
            result, _, identity, _ = self.exercise(directory, large=True)
            self.assertTrue(result["complete"] and result["target_boundary_solved"])
            self.assertLessEqual(result["construction"]["protection_equality_residual_norm"], 1e-12)
            self.assertFalse(result["protected_logit_drift_passed"] or result["protected_nll_consistency_passed"]
                             or result["protected_boundary_solved"] or result["joint_boundary_solved"])
            self.assertGreater(result["protection_assessment"]["full_vocabulary_max_abs_logit_drift"], 1e-5)
            self.assertGreater(result["installation"]["effective_protection_residual_max_abs"], 1e-5)
            self.assertTrue(identity.check_parent())

    def test_registered_Gram_rejection_keeps_parent_panel_but_no_candidate(self):
        with tempfile.TemporaryDirectory() as directory:
            result, _, _, _ = self.exercise(directory, singular=True)
            self.assertTrue(result["complete"])
            self.assertFalse(result["joint_boundary_solved"] or result["target_boundary_solved"])
            self.assertIsNone(result["protected_boundary_solved"])
            self.assertIn("parent_protection_metrics", result)
            counts = validate_counts(result, protocol())
            self.assertEqual((counts["ordinary_forwards"], counts["ordinary_prompts"], counts["ordinary_input_token_visits"],
                              counts["candidate_installations"]), (3, 18, 2305, 0))

    def test_wrong_first_actual_token_skips_second_and_still_evaluates_protection(self):
        with tempfile.TemporaryDirectory() as directory:
            result, _, _, observer = self.exercise(directory, first_wrong=True)
            self.assertTrue(result["complete"] and result["protected_boundary_solved"])
            self.assertFalse(result["target_boundary_solved"] or result["joint_boundary_solved"])
            self.assertNotIn("candidate_greedy_2", dict(observer.contexts))
            counts = validate_counts(result, protocol())
            self.assertEqual((counts["ordinary_forwards"], counts["ordinary_prompts"], counts["ordinary_input_token_visits"]),
                             (5, 35, 4481))

    def test_candidate_protection_failure_preserves_target_evidence_and_restores(self):
        with tempfile.TemporaryDirectory() as directory:
            result, _, identity, _ = self.exercise(directory, failure="candidate_protection")
            self.assertFalse(result["complete"] or result["protocol_completed"] or result["joint_boundary_solved"])
            self.assertTrue(result["target_boundary_solved"] and result["parent_restored"] and identity.check_parent())
            self.assertIsNone(result["protected_boundary_solved"])
            self.assertEqual((result["forward_counts"]["calls_started"], result["forward_counts"]["calls_completed"]), (6, 5))


if __name__ == "__main__":
    unittest.main()
