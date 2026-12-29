"""Synthetic controls for the optional readout construction. No external data."""
from decimal import Decimal
from itertools import product
import unittest

import numpy as np

if __package__:
    from . import envelope_readout as er
else:
    import envelope_readout as er


class ReadoutEnvelope(unittest.TestCase):
    def setUp(self):
        self.x = np.eye(4, dtype=np.float32)
        self.z = np.zeros((4, 2), dtype=np.float32)
        self.y = np.array([0, 1, 0, 1])
        self.g = np.arange(4)
        self.w = np.zeros((5, 2), dtype=np.float32)

    def trial(self):
        d, record = er.propose(self.x, self.z, self.y, self.g, 4)
        w = d.astype("f4")
        scores = self.x @ w[:-1] + w[-1]
        return w, scores, record

    def test_positive_step_and_bounded_work(self):
        w, z, log = self.trial()
        self.assertLess(max(log["raw_bounds"]), 0)
        self.assertLessEqual(log["estimated_gap"], 1e-4)
        self.assertEqual(len(log["trace"]), 6)
        self.assertTrue(all(t["moves"] <= 12 and t["searches"] <= 240 for t in log["trace"]))
        r = er.envelope(self.z, z, self.y, self.g, 4, self.w, w)
        self.assertTrue(r["passed"])
        self.assertLess(Decimal(r["net_upper"]), 0)

    def test_exact_neighbor_corners(self):
        w, z, _ = self.trial()
        r = er.envelope(self.z, z, self.y, self.g, 4, self.w, w)
        seen = 0
        for i in range(4):
            previous = np.nextafter(z[i], np.float32(-np.inf))
            next_values = np.nextafter(z[i], np.float32(np.inf))
            rline = (np.full(2, 0.5) - np.eye(2)[self.y[i]])
            for vals in product(*zip(previous, z[i], next_values)):
                d = np.array(vals, dtype=float)
                bound = rline @ d + (d @ d) / 4
                self.assertLessEqual(bound, float(r["neighbor_upper"][i]))
                seen += 1
        self.assertEqual(seen, 36)

    def test_optimizer_on_symmetric_inputs(self):
        step, report = er.propose(self.x, self.z, self.y, self.g, 4)
        # The penalized total is minimized by an identity design step of 1/3
        # per signed coordinate. Other terms are strictly smaller there.
        exact = np.vstack(((2 * np.eye(2)[self.y] - 1) / 3, np.zeros((1, 2))))
        np.testing.assert_allclose(step, exact, atol=1e-5, rtol=0)
        self.assertLessEqual(report["dual"], report["nominal_max"] + 1e-12)

    def test_line_intersection(self):
        a = np.array([[[-3.]], [[-1.]]])
        b = np.array([[[8.]], [[1.]]])
        alpha, _, costs = er._line(a, b, np.ones((1, 1)))
        self.assertAlmostEqual(alpha, 4 / 7)
        self.assertAlmostEqual(costs[0], costs[1])

    def test_not_improved(self):
        w, z, _ = self.trial()
        self.assertFalse(er.envelope(self.z, -z, self.y, self.g, 4, self.w, w)["passed"])

    def test_zero_equality(self):
        self.assertEqual(er.classify_change(self.w, self.w.copy()), "unchanged_bytes")

    def test_signed_zero_only(self):
        neg = -self.w
        self.assertEqual(er.classify_change(self.w, neg), "unchanged_values")

    def test_unrepresentable_neighbor(self):
        w, z, _ = self.trial()
        z[0, 0] = np.finfo(np.float32).max
        with self.assertRaises(er.NoTrial):
            er.envelope(self.z, z, self.y, self.g, 4, self.w, w)

    def test_incomplete_group(self):
        with self.assertRaises(er.NoTrial):
            er.propose(self.x, self.z, self.y, self.g, 5)

    def test_zero_energy(self):
        logits = np.full_like(self.z, -1e4)
        logits[np.arange(4), self.y] = 1e4
        with self.assertRaises(er.NoTrial):
            er.propose(self.x, logits, self.y, self.g, 4)

    def test_nonfinite(self):
        self.x[1, 1] = np.nan
        with self.assertRaises(er.NoTrial):
            er.propose(self.x, self.z, self.y, self.g, 4)

    def test_label_domain(self):
        with self.assertRaises(er.NoTrial):
            er.propose(self.x, self.z, self.y + 2, self.g, 4)

    def test_wrong_precision(self):
        with self.assertRaises(er.NoTrial):
            er.propose(self.x, self.z.astype("f8"), self.y, self.g, 4)


if __name__ == "__main__":
    unittest.main()
