"""Synthetic checks for the fixed Pen score transform."""

from itertools import product
import unittest

import numpy as np

if __package__:
    from . import tail_baseline as tb
else:
    import tail_baseline as tb


def reference(row):
    entries = [float(v) for v in row]
    cutoff = sorted(entries, reverse=True)[2]
    return [x - min(1.0, max(0.0, cutoff - x)) for x in entries]


class TailBaselineTests(unittest.TestCase):
    def test_drop_cap_boundary_and_original_column_order(self):
        z = [[3.5, 0, 3, 6, 4, -1, 5, 3.75, 2.99, 3.25]]
        expected = [[3, -1, 2, 6, 4, -2, 5, 3.5, 2.99 - 1, 2.5]]
        np.testing.assert_array_equal(tb.calibrate(z), expected)

    def test_ties_are_preserved_including_all_equal(self):
        z = np.array([[2, 3, 2, -1, 3, 2, 1, 0, 2, 2], [0] * 10])
        expected = [[2, 3, 2, -2, 3, 2, 0, -1, 2, 2], [0] * 10]
        np.testing.assert_array_equal(tb.calibrate(z), expected)

    def test_exhaustive_small_rows(self):
        cases = [list(row) * 2 for row in product((-1.0, -0.25, 0.0, 0.5, 2.0), repeat=5)]
        scores = np.asarray(cases, dtype=np.float32)
        actual = tb.calibrate(scores)
        np.testing.assert_array_equal(actual, [reference(row) for row in cases])
        np.testing.assert_array_equal(actual.argmax(axis=1), scores.argmax(axis=1))
        np.testing.assert_array_equal(actual == actual.max(axis=1, keepdims=True),
                                      scores == scores.max(axis=1, keepdims=True))

    def test_read_only_view_and_fresh_output(self):
        for dtype in ("<f4", ">f4", "<f8", ">f8"):
            with self.subTest(dtype=dtype):
                source = np.arange(60, dtype=dtype).reshape(3, 20)
                z = source[:, ::-2]
                prior = source.tobytes()
                z.flags.writeable = False
                out = tb.calibrate(z)
                self.assertEqual(out.dtype, np.dtype("float64"))
                self.assertFalse(np.shares_memory(out, z))
                np.testing.assert_array_equal(out, [reference(row) for row in z])
                out.fill(-1)
                self.assertEqual(source.tobytes(), prior)

    def test_row_partition_and_permutation(self):
        z = np.random.default_rng(17).normal(size=(27, 10))
        out = tb.calibrate(z)
        segmented = np.concatenate([tb.calibrate(s) for s in np.array_split(z, 4)])
        np.testing.assert_array_equal(out, segmented)
        np.testing.assert_array_equal(tb.calibrate(z[::-1, ::-1]), out[::-1, ::-1])
        np.testing.assert_array_equal(out, [reference(row) for row in z])

    def test_finite_extremes_with_strict_error_settings(self):
        big = np.finfo("float64").max
        z = [[big] * 3 + [-big] * 7, [big] * 2 + [-big] * 8]
        with np.errstate(all="raise"):
            before = np.geterr()
            np.testing.assert_array_equal(tb.calibrate(z), z)
            self.assertEqual(np.geterr(), before)

    def test_no_implicit_temperature_and_repeat_is_a_distinct_operation(self):
        z = [[4, 3, 2, 1.5, 1, 0, -1, -2, -3, -4]]
        out = tb.calibrate(z)
        np.testing.assert_array_equal(out, [[4, 3, 2, 1, 0, -1, -2, -3, -4, -5]])
        np.testing.assert_array_equal(tb.calibrate(out), [[4, 3, 2, 0, -1, -2, -3, -4, -5, -6]])

    def test_invalid_shapes_and_score_types(self):
        invalid = [np.empty((0, 10)), np.zeros(10), np.zeros((1, 9)), np.zeros((1, 11)),
                   np.zeros((1, 1, 10)), [[0] * 10, [0]], np.ma.masked_all((1, 10))]
        invalid.extend(np.zeros((1, 10), dtype=dtype) for dtype in ("bool", "O", "complex128", "U2"))
        invalid.extend([[v] * 10] for v in (np.inf, -np.inf, np.nan, 2**53 + 1, -(2**53 + 1)))
        for i, z in enumerate(invalid):
            with self.subTest(index=i), self.assertRaises(ValueError):
                tb.calibrate(z)


if __name__ == "__main__":
    unittest.main()
