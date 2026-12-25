"""Synthetic control-flow and RN32 cases only; no Torch, model or remote run."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from correction_core import run_arm
from frozen_j_math import section_guard

HERE = Path(__file__).resolve().parent
PROTOCOL = json.loads((HERE / "PROTOCOL.json").read_text())


class SyntheticIdentity:
    def __init__(self, parent):
        self.parent = np.asarray(parent, dtype=np.float32)
        self.current = self.parent.copy()
        self.buffer = np.array([7.0], dtype=np.float32)
        self.saved_buffer = self.buffer.copy()
        self.installations, self.inputs = [], []
        self.parent_sha = self.state_sha()

    def state_sha(self):
        return hashlib.sha256(self.current.tobytes() + self.buffer.tobytes()).hexdigest()

    def check_parent(self):
        np.testing.assert_array_equal(self.current, self.parent)
        np.testing.assert_array_equal(self.buffer, self.saved_buffer)
        if self.state_sha() != self.parent_sha:
            raise ValueError("synthetic parent not restored")
        return True

    def expected_sha(self, coefficients):
        stored = np.asarray(self.parent.astype(np.float64) + coefficients, dtype=np.float32)
        return hashlib.sha256(stored.tobytes() + self.saved_buffer.tobytes()).hexdigest()

    @contextmanager
    def install(self, _blocks, coefficients, name):
        self.check_parent()
        self.inputs.append(coefficients.copy())
        record = {"arm": name, "restoration_verified": False}
        self.installations.append(record)
        try:
            self.current = np.asarray(self.parent.astype(np.float64) + coefficients, dtype=np.float32)
            delta = self.current.astype(np.float64) - self.parent.astype(np.float64)
            record.update(installed_parameter_buffer_sha256=self.state_sha(),
                summary={"effective_linear_change": delta.tolist(), "effective_norm": float(np.linalg.norm(delta)),
                         "per_parameter": [{"synthetic": True}]})
            yield record
        finally:
            self.current = self.parent.copy()
            self.buffer = self.saved_buffer.copy()
            record["restoration_verified"] = self.check_parent()


class CorrectionTests(unittest.TestCase):
    def run_case(self, function, parent=(1.0, 1.0), epsilon=0.05):
        temporary = tempfile.TemporaryDirectory(prefix="pft-frozen-j-unit-")
        self.addCleanup(temporary.cleanup)
        output = Path(temporary.name)
        (output / "INSTALLATION_DETAILS").mkdir()
        identity = SyntheticIdentity(parent)
        z0, pg = np.full(2, epsilon), np.array([-2.0, -3.0])
        original = {"name": "synthetic_inverse", "epsilon": epsilon,
            "coefficients": z0.tolist(), "actual_log_probs": (pg + epsilon).tolist(),
            "installation": {"installed_parameter_buffer_sha256": identity.expected_sha(z0)}}
        counts = dict(section_linear_solves_started=0, section_linear_solves_completed=0,
                      candidate_installations_started=0, candidate_installations_completed=0)
        calls = []
        def observe(label):
            calls.append(label)
            delta = identity.current.astype(np.float64) - identity.parent.astype(np.float64)
            return function(delta, identity), {"synthetic_only": True}
        report = run_arm(identity, {}, np.eye(2), original, pg, PROTOCOL, observe,
            {identity.parent_sha: {"label": "parent"}}, counts, output)
        identity.check_parent()
        return report, counts, identity, calls, output

    def test_nonlinear_case_uses_registered_update_and_first_success(self):
        report, counts, identity, calls, output = self.run_case(
            lambda u, _identity: np.array([-2.0, -3.0]) + u + 2*u*u)
        self.assertTrue(report["solved"])
        self.assertGreater(len(calls), 1)
        self.assertLessEqual(len(calls), 12)
        self.assertLessEqual(report["points"][-1]["residual_l2"], 1e-6)
        self.assertTrue(all(p["residual_l2"] > 1e-6 for p in report["points"][:-1]))
        for before, after in zip(report["points"], report["points"][1:]):
            np.testing.assert_array_equal(np.array(before["section_z"]) + before["target_minus_actual"],
                                          after["section_z"])
        self.assertEqual(counts["candidate_installations_completed"], len(calls))
        self.assertTrue(all(p["state_before_install"] == identity.parent_sha for p in report["points"]))
        self.assertEqual(len(list((output / "INSTALLATION_DETAILS").glob("*.json"))), len(calls))

    def test_real_RN32_plateau_stops_before_second_forward(self):
        report, counts, identity, calls, _out = self.run_case(
            lambda u, _identity: np.array([-2.0, -3.0]) + u, parent=(1e6, 1e6))
        self.assertFalse(report["solved"])
        self.assertEqual(report["status"], "repeated_installed_state")
        self.assertEqual(len(calls), 1)
        self.assertEqual(counts["candidate_installations_completed"], 2)
        self.assertNotEqual(report["points"][0]["section_z"], report["points"][1]["section_z"])
        self.assertEqual(report["points"][0]["installed_parameter_buffer_sha256"],
                         report["points"][1]["installed_parameter_buffer_sha256"])
        self.assertFalse(report["points"][1]["model_forward_attempted"])

    def test_norm_guard_rejects_new_z_before_installation(self):
        report, counts, _identity, calls, _out = self.run_case(
            lambda _u, _identity: np.array([-3.0, -4.0]))
        self.assertEqual(report["status"], "section_norm_exceeded")
        self.assertEqual(len(calls), 1)
        self.assertEqual(counts["candidate_installations_started"], 1)
        self.assertEqual(len(report["points"]), 2)
        self.assertFalse(report["points"][-1]["admitted"])

    def test_twelve_unique_points_stop_without_relaxed_threshold_or_extra_forward(self):
        report, counts, _identity, calls, _out = self.run_case(
            lambda _u, _identity: np.array([-2.0, -3.0]) + 0.05 + 1e-5)
        self.assertEqual(report["status"], "point_limit")
        self.assertFalse(report["solved"])
        self.assertEqual(len(calls), 12)
        self.assertEqual(len(report["points"]), 12)
        self.assertEqual(counts["candidate_installations_completed"], 12)
        self.assertTrue(all(point["threshold"] == 1e-6 for point in report["points"]))
        self.assertEqual(len({p["installed_parameter_buffer_sha256"] for p in report["points"]}), 12)
        from run_correction import validate_counts
        arms = {name: dict(report) for name in PROTOCOL["old_inverse_arm_names"]}
        aggregate = {"protocol_completed": True, "all_targets_solved": False, "complete": False,
            "parent_parameters_and_buffers_restored": True, "arms": arms,
            "ordinary_totals": {"calls_started": 38, "calls_completed": 38,
                "prompts_started": 76, "input_token_visits_started": 9728},
            "counts": {**{key: 3*value for key, value in counts.items()},
                       "new_reverse_autograd_calls": 0, "new_jvp_calls": 0}}
        self.assertEqual(validate_counts(aggregate, PROTOCOL)["evaluated_candidate_points"], 36)
        aggregate["complete"] = True
        with self.assertRaisesRegex(ValueError, "protocol completion"):
            validate_counts(aggregate, PROTOCOL)

    def test_forward_exception_restores_parameter_and_buffer_and_retains_failure(self):
        def broken(_u, identity):
            identity.buffer[:] = -99
            raise RuntimeError("synthetic observation failure")
        report, _counts, identity, calls, output = self.run_case(broken)
        self.assertEqual(report["status"], "point_failure")
        self.assertFalse(report["solved"])
        self.assertEqual(len(calls), 1)
        self.assertTrue(report["points"][0]["parent_restored"])
        self.assertIn("synthetic observation failure", report["points"][0]["error"])
        detail = json.loads(next((output / "INSTALLATION_DETAILS").glob("*.json")).read_text())
        self.assertTrue(detail["restoration_verified"])
        np.testing.assert_array_equal(identity.buffer, [7.0])

    def test_nonfinite_values_are_rejected_and_evidence_remains_finite_JSON(self):
        report, _counts, _identity, calls, _output = self.run_case(
            lambda _u, _identity: np.array([np.nan, -3.0]))
        self.assertEqual(report["status"], "point_failure")
        self.assertEqual(len(calls), 1)
        self.assertFalse(report["solved"])
        json.dumps(report, allow_nan=False)
        guard = section_guard(np.array([np.inf, 0.0]), 0.1, 2.0)
        self.assertFalse(guard["admitted"])
        self.assertEqual(guard["reason"], "nonfinite_section_coefficients")
        json.dumps(guard, allow_nan=False)


if __name__ == "__main__":
    unittest.main()


