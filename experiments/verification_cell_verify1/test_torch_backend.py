import importlib.util
import math
import unittest

from .torch_backend import candidate_ids, sequence_log_probability


class Tokenizer:
    def __init__(self, yes, no):
        self.ids = {"YES": yes, "NO": no}

    def encode(self, label, **_):
        return self.ids[label]


class CandidateTests(unittest.TestCase):
    def test_candidate_sequences_cannot_alias_or_prefix_one_another(self):
        for yes, no in [([], [1]), ([1], [1]), ([1], [1, 2]), ([1, 2], [1]), ([1] * 9, [2])]:
            with self.assertRaises(ValueError):
                candidate_ids(Tokenizer(yes, no))
        self.assertEqual(candidate_ids(Tokenizer([1, 2], [3])), [[1, 2], [3]])

    @unittest.skipUnless(importlib.util.find_spec("torch"), "real tensor check runs on the cloud Torch runtime")
    def test_multitoken_score_uses_chain_rule_and_correct_offset(self):
        import torch
        probabilities = torch.tensor([[0.9, 0.1], [0.25, 0.75], [0.6, 0.4]], dtype=torch.float64)
        actual = sequence_log_probability(probabilities.log(), 2, [1, 0])
        self.assertAlmostEqual(actual, math.log(0.75) + math.log(0.6), places=6)
        with self.assertRaises(ValueError):
            sequence_log_probability(probabilities.log(), 1, [1, 0])


if __name__ == "__main__":
    unittest.main()
