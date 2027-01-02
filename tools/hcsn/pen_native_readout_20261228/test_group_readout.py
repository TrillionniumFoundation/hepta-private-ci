"""Synthetic tests with no external model or data dependencies."""
from decimal import Decimal
import unittest

import numpy as np

if __package__:
    from .group_readout import NoStep, certify, propose
else:
    from group_readout import NoStep, certify, propose


class GroupReadout(unittest.TestCase):
    def setUp(self):
        self.x = np.eye(6, dtype=np.float32)
        self.y = np.array([0, 1, 2, 2, 1, 0])
        self.g = np.arange(6)
        self.z = np.zeros((6, 3), dtype=np.float32)
        self.parent = np.zeros((7, 3), dtype=np.float32)

    def candidate(self):
        step, report = propose(self.x, self.z, self.y, self.g, 6)
        new = step.astype(np.float32)
        scores = self.x @ new[:-1] + new[-1]
        return new, scores, report

    def proof(self, scores, new):
        return certify(self.z, scores, self.y, self.g, 6, self.parent, new)

    def test_direct_positive(self):
        new, scores, meta = self.candidate()
        self.assertLess(max(meta["nominal_bounds"]), 0)
        proof = self.proof(scores, new)
        self.assertTrue(proof["passed"])
        self.assertLess(max(map(Decimal, proof["convex_upper"])), 0)

    def test_identical_is_not_a_step(self):
        self.assertFalse(self.proof(self.z, self.parent)["passed"])

    def test_one_worse_group(self):
        new, scores, _ = self.candidate()
        scores[0] = -scores[0]
        self.assertFalse(self.proof(scores, new)["passed"])

    def test_cost_can_dominate(self):
        new, scores, _ = self.candidate()
        self.assertFalse(self.proof(scores, new * 100)["passed"])

    def test_missing_group(self):
        with self.assertRaises(NoStep):
            propose(self.x, self.z, self.y, self.g, 7)

    def test_duplicate_gradients_decline(self):
        with self.assertRaises(NoStep):
            propose(np.ones_like(self.x), self.z, self.y, self.g, 6)

    def test_exactly_flat_binary_gradient(self):
        labels = np.arange(6) % 2
        with self.assertRaises(NoStep):
            propose(np.ones_like(self.x), self.z[:, :2], labels, np.zeros_like(labels), 1)

    def test_balanced_thirds_can_never_pass_final_guard(self):
        # A floating approximation to 1/3 may leave a small nonzero gradient.
        x = np.ones_like(self.x)
        g = np.zeros_like(self.y)
        try:
            step, _ = propose(x, self.z, self.y, g, 1)
        except NoStep:
            return
        new = step.astype(np.float32)
        z = x @ new[:-1] + new[-1]
        cert = certify(self.z, z, self.y, g, 1, self.parent, new)
        self.assertFalse(cert["passed"])

    def test_label_bounds(self):
        with self.assertRaises(NoStep):
            propose(self.x, self.z, self.y + 4, self.g, 6)

    def test_binary32_only(self):
        with self.assertRaises(NoStep):
            self.proof(self.z.astype(np.float64), self.parent)

    def test_use_supplied_native_scores(self):
        new, scores, _ = self.candidate()
        scores[0] = self.z[0]
        self.assertFalse(self.proof(scores, new)["passed"])

    def test_agreement_under_reordering(self):
        a = propose(self.x, self.z, self.y, self.g, 6)[0]
        b = propose(self.x[::-1], self.z[::-1], self.y[::-1], self.g[::-1], 6)[0]
        np.testing.assert_allclose(a, b, atol=1e-12, rtol=1e-12)

    def test_nonfinite(self):
        self.z[0, 0] = np.inf
        with self.assertRaises(NoStep):
            self.proof(self.z, self.parent)


if __name__ == "__main__":
    unittest.main()
