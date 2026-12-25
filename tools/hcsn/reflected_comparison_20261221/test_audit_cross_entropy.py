"""Functional saved-head CE tests; no model, dataset, or stored-result rewrite."""
from pathlib import Path
import unittest

import numpy as np

from audit_direct_common import Audit


class CrossEntropyOffsetTests(unittest.TestCase):
    def setUp(self):
        self.audit = Audit(Path(__file__).resolve().parent)

    def test_ordinary_uniform_loss_is_preserved(self):
        values = self.audit.ce(np.zeros((3, 10)), np.array([0, 3, 9]))
        np.testing.assert_allclose(values, np.log(10.0), rtol=0, atol=1e-12)

    def test_uniform_loss_is_invariant_to_finite_common_offsets(self):
        shifts = [2.0**30, 2.0**54, 2.0**55, -(2.0**55)]
        logits = np.repeat(np.array(shifts)[:, None], 10, axis=1)
        values = self.audit.ce(logits, np.array([0, 3, 9, 0]))
        np.testing.assert_allclose(
            values,
            np.log(10.0),
            rtol=0,
            atol=1e-12,
            err_msg="CE01 common-offset invariance",
        )

    def test_equal_distributions_do_not_pass_the_candidate_ce_gate(self):
        logits = np.array([[0.0] * 10, [2.0**55] * 10])
        before, after = self.audit.ce(logits, np.array([0, 0]))
        self.assertEqual(int(np.argmax(logits[0])), int(np.argmax(logits[1])))
        self.assertFalse(
            after < before - 1e-10,
            "CE01 equal distributions passed the strict candidate CE gate",
        )


if __name__ == "__main__":
    unittest.main()
