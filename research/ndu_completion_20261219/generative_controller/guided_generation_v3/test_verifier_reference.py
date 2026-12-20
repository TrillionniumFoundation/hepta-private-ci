"""Independent verifier's scale restoration without model calls."""
from pathlib import Path
import sys
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "ascii_mask_decoder"))
sys.path.insert(0, str(ROOT))
from lookahead import BackwardLookahead, normalized_log_probabilities
from verify_originals import absolute_backward_reference


class VerifierReferenceTests(unittest.TestCase):
    def test_scaled_reference_recovers_all_absolute_states(self):
        rng = np.random.default_rng(328)
        log_prob = normalized_log_probabilities(rng.normal(size=(95**2,94)))
        for mask in ("a_c_", "a_c_d_", "p_t b_w_"):
            guide = BackwardLookahead(log_prob, mask)
            reference = absolute_backward_reference(np.exp(log_prob), mask)
            for position, values in enumerate(reference):
                for context, expected in values.items():
                    self.assertAlmostEqual(guide.value(position, context), expected, places=11)

    def test_known_byte_probability_and_terminal_one(self):
        prob = np.full((95**2,94),1/94)
        reference = absolute_backward_reference(prob,"a_b_")
        self.assertAlmostEqual(np.exp(reference[0][94*95+94]),(1/94)*(93/94)*(1/94)*(93/94),places=14)
        self.assertTrue(all(value == 0. for value in reference[-1].values()))


if __name__ == "__main__":
    unittest.main()
