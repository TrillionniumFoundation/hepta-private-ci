"""Input-boundary controls only: no cell, model, QR, ridge fit or SVD is run."""
from contextlib import ExitStack
import unittest
from unittest import mock
import warnings

import numpy as np

from . import editing, model


class InputContractChecks(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.forbidden = []
        for owner, name in (
            (model.CLOCK, "load_cells"),
            (model.CLOCK.Stem, "step"),
            (model, "ObservationBank"),
            (editing, "leaf"),
            (editing, "merge"),
            (editing, "transport"),
            (editing, "ridge_recover"),
            (editing, "objective"),
            (np.linalg, "svd"),
        ):
            mocked = self.stack.enter_context(mock.patch.object(
                owner, name, side_effect=AssertionError("No model or fitting work allowed in input controls")))
            self.forbidden.append(mocked)

    def tearDown(self):
        for forbidden in self.forbidden:
            forbidden.assert_not_called()

    def assert_real_rejected(self, call):
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always")
            with self.assertRaisesRegex(ValueError, "[Rr]eal"):
                call()
        self.assertEqual(captured, [])

    def test_f32_overflow_refused_before_return_or_archive(self):
        field = np.zeros((2, 24), dtype=np.float64)
        field[0, 0], field[1, 0] = -1e100, 1e100
        self.assertTrue(np.isfinite(field).all())
        with np.errstate(over="ignore"):
            with self.assertRaisesRegex(ValueError, "finite after F32"):
                model.frozen_field(field)
            with mock.patch.object(np, "savez", side_effect=AssertionError("Invalid field reached archive")) as writer:
                with self.assertRaisesRegex(ValueError, "finite after F32"):
                    model.dumps_fields({"candidate": field}, {"control": "input-contract"})
                writer.assert_not_called()

    def test_finite_f32_boundary_keeps_exact_immutable_roundtrip(self):
        maximum = np.finfo(np.float32).max
        field = np.zeros((2, 24), dtype=np.float64)
        field[0, 0], field[1, 0] = -float(maximum), float(maximum)
        expected = np.asarray(field, dtype="<f4").tobytes()
        frozen = model.frozen_field(field)
        self.assertEqual(frozen.dtype.str, "<f4")
        self.assertEqual(frozen.tobytes(), expected)
        self.assertFalse(frozen.flags.writeable)
        field[:] = 0
        self.assertEqual(frozen.tobytes(), expected)
        binding = {"control": "finite-F32-boundary"}
        restored = model.loads_fields(model.dumps_fields({"candidate": frozen}, binding), binding)
        self.assertEqual(set(restored), {"candidate"})
        self.assertEqual(restored["candidate"].tobytes(), expected)
        self.assertFalse(restored["candidate"].flags.writeable)

    def test_score_rejects_complex_field_and_design_before_cast(self):
        field = np.zeros((2, 24))
        field[:, 0] = (-.5, .5)
        design = np.zeros((2, 24))
        design[:, 0] = (1., -1.)
        for dtype in (np.complex64, np.complex128):
            with self.subTest(dtype=dtype.__name__):
                complex_field = field.astype(dtype)
                complex_field[:, 0] += np.array([-1j, 1j], dtype=dtype)
                self.assert_real_rejected(lambda: model.score(complex_field, design))
                complex_design = design.astype(dtype)
                complex_design[0, 0] += 1j
                self.assert_real_rejected(lambda: model.score(field, complex_design))
                self.assert_real_rejected(lambda: model.score(field, design.astype(dtype)))

    def test_field_hash_rejects_complex_before_materialization(self):
        field = np.zeros((2, 24), dtype=np.complex128)
        field[:, 0] = (-1j, 1j)
        self.assert_real_rejected(lambda: model.field_hash(field))

    def test_fit_rejects_complex_design_or_labels_before_fitting(self):
        design = np.zeros((2, 24))
        design[:, 0] = (1., -1.)
        labels = np.array([1., -1.])
        kinds = np.array(["static", "markov"])
        row_ids = np.array([1, 2], dtype=np.int64)
        prior = np.zeros((2, 24))
        complex_design = design.astype(np.complex128)
        complex_design[0, 0] += 1j
        complex_labels = labels.astype(np.complex128)
        complex_labels[0] += 1j
        self.assert_real_rejected(lambda: editing.fit_candidates(
            complex_design, labels, kinds, row_ids, prior, "input-control"))
        self.assert_real_rejected(lambda: editing.fit_candidates(
            design, complex_labels, kinds, row_ids, prior, "input-control"))

    def test_rank_witness_rejects_complex_before_reduction(self):
        for dtype in (np.complex64, np.complex128):
            with self.subTest(dtype=dtype.__name__):
                rows = np.eye(2, dtype=dtype)
                rows[0, 0] += 1j
                self.assert_real_rejected(lambda: editing.exact_stored_rank_witness(rows))

    def test_protection_geometry_rejects_complex_before_svd(self):
        rows = np.zeros((2, 24), dtype=np.complex128)
        rows[0, 0] = 1 + 1j
        kinds = np.array(["markov", "forced"])
        self.assert_real_rejected(lambda: editing.retention_geometry(rows, kinds))

    def test_real_score_and_rank_preserve_exact_results(self):
        field = np.zeros((2, 24), dtype=np.float64)
        field[0, :2], field[1, :2] = (-.25, -.5), (.25, .5)
        design = np.zeros((2, 24), dtype=np.float64)
        design[0, :2], design[1, :2] = (2., 3.), (-4., .5)
        np.testing.assert_array_equal(model.score(field, design), [4., -1.5])
        rows = np.array([[1., 2., 3.], [0., 1., 4.], [0., 0., 1.]])
        self.assertEqual(editing.exact_stored_rank_witness(rows), {
            "modulus": 2147483647,
            "rank_lower_bound": 3,
            "original_pivot_rows": [0, 1, 2],
            "full_column_rank_certified_for_stored_rows": True,
        })


if __name__ == "__main__":
    unittest.main(verbosity=2)
