"""Synthetic admission and failure checks for the v2 same-Q numerical repair."""

import io
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import numpy as np
from scipy import linalg

import prepare_problem as p
from test_owners import fixture


class QRefinementTests(unittest.TestCase):
    def setUp(self):
        self.q = np.array([[3.0, 0.25], [0.25, 2.0]], dtype=np.float64)
        self.g = np.array([[1.0, -0.5, 0.25], [-0.125, 2.0, -1.0]], dtype=np.float64)

    def forced_failure(self):
        with patch.object(p.np.linalg, "solve", return_value=np.zeros_like(self.g)), \
                patch.object(linalg, "lu_solve", return_value=np.zeros_like(self.g)):
            try:
                p.solve_q_proposal(self.q, self.g)
            except p.QProposalError as error:
                return error
        self.fail("five unchanged failing iterates were accepted")

    def test_direct_pass_is_bitwise_original_and_does_not_require_scipy(self):
        expected = -np.linalg.solve(self.q, self.g)
        with patch.dict(sys.modules, {"scipy": None, "scipy.linalg": None}):
            direction, record, arrays = p.solve_q_proposal(self.q, self.g)
        self.assertEqual(direction.tobytes(), expected.tobytes())
        self.assertEqual(record["status"], "accepted_direct")
        self.assertEqual(record["accepted_iteration"], 0)
        self.assertIsNone(record["scipy"])
        self.assertIsNone(record["factorization"])
        self.assertEqual(set(arrays), {"Q", "gradient", "direction_000"})

    def test_first_original_gate_pass_stops_without_additional_corrections(self):
        expected = -np.linalg.solve(self.q, self.g)
        with patch.object(p.np.linalg, "solve", return_value=np.zeros_like(self.g)), \
                patch.object(linalg, "lu_solve", wraps=linalg.lu_solve) as solve:
            direction, record, arrays = p.solve_q_proposal(self.q, self.g)
        self.assertEqual(solve.call_count, 1)
        self.assertEqual(record["accepted_iteration"], 1)
        self.assertEqual(record["refinement_steps_completed"], 1)
        self.assertEqual(record["original_absolute_threshold"], 1e-8 * max(1.0, np.linalg.norm(self.g)))
        self.assertFalse(record["trace"][0]["passes_original_dense_F64_absolute_gate"])
        self.assertTrue(record["trace"][1]["passes_original_dense_F64_absolute_gate"])
        np.testing.assert_allclose(direction, expected, rtol=1e-15, atol=1e-15)
        np.testing.assert_array_equal(arrays["Q"], self.q)
        np.testing.assert_array_equal(arrays["gradient"], self.g)
        self.assertEqual(set(arrays), {"Q", "gradient", "direction_000", "direction_001", "correction_001"})

    def test_exact_five_step_failure_retains_all_iterates_and_unchanged_gate(self):
        error = self.forced_failure()
        self.assertIn("after five", str(error))
        record = error.record
        self.assertEqual(record["status"], "rejected")
        self.assertIsNone(record["accepted_iteration"])
        self.assertEqual(record["refinement_steps_started"], 5)
        self.assertEqual(record["refinement_steps_completed"], 5)
        self.assertEqual([point["iteration"] for point in record["trace"]], list(range(6)))
        self.assertTrue(all(not point["passes_original_dense_F64_absolute_gate"] for point in record["trace"]))
        self.assertEqual(len(error.arrays), 13)
        self.assertGreater(record["wall_seconds"], 0)
        p.canonical(record)

    def test_no_extra_longdouble_precision_rejects_without_lu(self):
        actual = np.finfo
        def info(dtype):
            return types.SimpleNamespace(eps=actual(np.float64).eps) if dtype is np.longdouble else actual(dtype)
        with patch.object(p.np.linalg, "solve", return_value=np.zeros_like(self.g)), \
                patch.object(p.np, "finfo", side_effect=info), patch.object(linalg, "lu_factor") as factor:
            with self.assertRaises(p.QProposalError) as context:
                p.solve_q_proposal(self.q, self.g)
        factor.assert_not_called()
        self.assertIn("beyond F64", str(context.exception))
        self.assertEqual(context.exception.record["refinement_steps_started"], 0)

    def test_refinement_exception_is_retained_without_fallback(self):
        with patch.object(p.np.linalg, "solve", return_value=np.zeros_like(self.g)), \
                patch.object(linalg, "lu_solve", side_effect=RuntimeError("synthetic correction failure")) as solve:
            with self.assertRaises(p.QProposalError) as context:
                p.solve_q_proposal(self.q, self.g)
        self.assertEqual(solve.call_count, 1)
        self.assertEqual(context.exception.record["failed_stage"], "refinement_1")
        self.assertEqual(context.exception.record["refinement_steps_started"], 1)
        self.assertEqual(context.exception.record["refinement_steps_completed"], 0)

    def test_nonfinite_original_direction_is_rejected_and_json_remains_finite(self):
        with patch.object(p.np.linalg, "solve", return_value=np.full_like(self.g, np.nan)):
            with self.assertRaises(p.QProposalError) as context:
                p.solve_q_proposal(self.q, self.g)
        self.assertIsNone(context.exception.record["trace"][0]["original_dense_F64_residual_frobenius"])
        self.assertFalse(context.exception.record["trace"][0]["finite"])
        self.assertEqual(context.exception.record["refinement_steps_started"], 0)
        p.canonical(context.exception.record)

    def test_failed_main_retains_inputs_iterates_and_never_writes_owner_packets(self):
        error = self.forced_failure()
        _, _, data, _ = fixture()
        buffer = io.BytesIO()
        np.savez_compressed(buffer, **data)
        raw = buffer.getvalue()
        dimensions = dict(training_rows=13, protection_rows=7, features=4, classes=5, vocabulary=11)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            training = root / "TRAINING_OBSERVATIONS.npz"
            training.write_bytes(raw)
            (root / "PROTOCOL.json").write_bytes(p.canonical({"training": {
                "bytes": len(raw), "sha256": p.digest(raw), "dimensions": dimensions},
                "problems": {"colab_bounded": {}}}))
            output = root / "new_output"
            argv = ["prepare", "--problem", "colab_bounded", "--training", str(training),
                    "--source-freeze-sha256", "a" * 64, "--out", str(output)]
            with patch.object(p, "HERE", root), patch.object(p, "freeze", return_value={"files": {}}), \
                    patch.object(p, "make_problem", side_effect=error), patch.object(sys, "argv", argv):
                with self.assertRaises(p.QProposalError):
                    p.main()
                before = {file.name: file.read_bytes() for file in output.iterdir()}
                with self.assertRaises(FileExistsError):
                    p.main()
                self.assertEqual(before, {file.name: file.read_bytes() for file in output.iterdir()})
            self.assertEqual(set(before), {"Q_PROPOSAL_INPUTS_AND_ITERATES.npz", "Q_PROPOSAL.json", "PREPARATION_FAILED.json"})
            receipt = json.loads(before["Q_PROPOSAL.json"])
            self.assertEqual(receipt["source_training_sha256"], p.digest(raw))
            self.assertEqual(receipt["arrays_artifact"]["sha256"], p.digest(before["Q_PROPOSAL_INPUTS_AND_ITERATES.npz"]))
            with np.load(io.BytesIO(before["Q_PROPOSAL_INPUTS_AND_ITERATES.npz"]), allow_pickle=False) as arrays:
                self.assertEqual(set(arrays.files), set(error.arrays))
                for name in arrays.files:
                    self.assertEqual(arrays[name].tobytes(), error.arrays[name].tobytes())


if __name__ == "__main__":
    unittest.main()
