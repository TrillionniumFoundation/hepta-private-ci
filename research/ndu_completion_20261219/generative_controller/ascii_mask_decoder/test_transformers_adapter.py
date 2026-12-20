"""Pure adapter-boundary tests; Torch/Transformers and model dispatch are not used."""
import unittest

from mask_fsa import ConstraintError, MaskFSA, TokenBytes
from transformers_adapter import CommittedPrefix, check_legal_scores


class AdapterBoundaryTests(unittest.TestCase):
    def test_generated_state_comes_only_from_actual_suffix(self):
        prompt = CommittedPrefix((999, 12, 999))
        machine = MaskFSA("a_", TokenBytes({0: b"a", 1: b"b"}), [999])
        self.assertEqual(machine.allowed_token_ids(prompt.suffix([999, 12, 999])), (0,))
        self.assertEqual(machine.allowed_token_ids(prompt.suffix([999, 12, 999, 0])), (0, 1))
        self.assertEqual(machine.complete(prompt.suffix([999, 12, 999, 0, 1, 999])), "ab")

    def test_changed_shortened_or_invalid_committed_prefix_fails(self):
        prompt = CommittedPrefix((3, 4))
        for ids in ([3], [3, 5], [4, 3], [3, 4, -1], [3, 4, True], [3, 4, "1"]):
            with self.subTest(ids=ids), self.assertRaises(ConstraintError):
                prompt.suffix(ids)
        for ids in ((), (True,), (-1,), tuple(range(1025))):
            with self.subTest(ids=ids), self.assertRaises(ConstraintError):
                CommittedPrefix(ids)

    def test_no_legal_mass_or_nonfinite_legal_scores_fail(self):
        for values in ([], [float("nan")], [float("inf")], [-float("inf")], [1.0, float("nan")]):
            with self.subTest(values=values), self.assertRaises(ConstraintError):
                check_legal_scores(values)
        self.assertIsNone(check_legal_scores([-1000.0, -0.0, 1.5, 1000.0]))

    def test_claimed_completion_cannot_replace_a_terminal_token(self):
        prompt = CommittedPrefix((10, 11))
        machine = MaskFSA("a_", TokenBytes({0: b"a", 1: b"b"}), [999])
        with self.assertRaises(ConstraintError):
            machine.complete(prompt.suffix([10, 11, 0, 1]))
        with self.assertRaises(ConstraintError):
            machine.complete(prompt.suffix([10, 11, 999]))


if __name__ == "__main__":
    unittest.main()
