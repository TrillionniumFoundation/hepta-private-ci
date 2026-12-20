"""Target-free behavioral checks for prompt binding and committed-token state."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ascii_mask_decoder"))
from adapter import MaskTokenProcessor, prompt_text
from mask_fsa import ConstraintError, TokenBytes


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.table = TokenBytes({0: b"a", 1: b"b", 2: b"c", 3: b"d", 4: b"ab", 5: b"cd"})
        self.processor = MaskTokenProcessor("a_c_", self.table, [6], [91, 92])

    def test_committed_tokens_determine_state(self):
        self.assertEqual(self.processor.allowed_for([91, 92]), (0, 4))
        self.assertEqual(self.processor.allowed_for([91, 92, 4]), (2, 5))
        self.assertEqual(self.processor.allowed_for([91, 92, 4, 5]), (6,))
        self.assertEqual(self.processor.machine.complete([4, 5, 6]), "abcd")

    def test_alternate_tokenization_has_same_output(self):
        self.assertEqual(self.processor.machine.complete([0, 1, 2, 3, 6]), "abcd")
        self.assertEqual(self.processor.machine.maximum_new_tokens, 5)

    def test_changed_and_truncated_prompt_rejected(self):
        for row in ([90, 92], [91], [], [91, 92, 1]):
            with self.subTest(row=row), self.assertRaises(ConstraintError):
                self.processor.allowed_for(row)

    def test_partial_and_post_eos_not_completed(self):
        for row in ([4, 5], [6], [4, 5, 6, 0]):
            with self.subTest(row=row), self.assertRaises(ConstraintError):
                self.processor.machine.complete(row)

    def test_no_generation_after_termination(self):
        with self.assertRaises(ConstraintError):
            self.processor.allowed_for([91, 92, 4, 5, 6])

    def test_cohort_mask_contract_is_applied(self):
        for damaged in ("abc", "_bc_", "abc_", "a_c_ "):
            with self.subTest(mask=damaged), self.assertRaises(ConstraintError):
                MaskTokenProcessor(damaged, self.table, [6], [91])

    def test_prompt_preserves_raw_mask(self):
        self.assertTrue(prompt_text("a_c_").endswith("Damaged caption: a_c_"))
        self.assertNotIn("target", prompt_text("a_c_").lower())


if __name__ == "__main__":
    unittest.main()
