import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

import study


class HorizonDiagnosticTests(unittest.TestCase):
    def test_equal_scores_reproduce_uniform_original_rule(self):
        np.testing.assert_array_equal(study.proposal_probabilities([0.5] * 8), np.full(8, 0.125))
        for invalid in ([0.5] * 7, [float("nan")] * 8, [float("inf")] * 8):
            with self.assertRaises(ValueError):
                study.proposal_probabilities(invalid)

    def test_rank_reversal_is_not_hidden_by_ties(self):
        result = study.rank_diagnostic([1, 1, 0], [0, 1, 2])
        self.assertEqual(result["discordant"], 2)
        self.assertEqual(result["tie_in_either"], 1)
        self.assertEqual(result["short_argmax_long_score_regret"], 2)
        self.assertTrue(result["argmax_changed"])

    def test_constant_ranking_has_no_defined_correlation(self):
        result = study.rank_diagnostic([1, 1, 1], [2, 1, 0])
        self.assertIsNone(result["spearman_with_average_ties"])

    def test_final_audit_requires_full_unchanged_selection(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "frozen.json"
            frozen = {"rows": [{"seed": seed, "arms": {arm: {} for arm in sorted(study.ARMS)}} for seed in study.SEEDS]}
            study.write_new(path, frozen)
            pin = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(study.read_frozen_selection(path, pin), frozen)
            changed = json.loads(path.read_text())
            changed["rows"][0]["arms"].pop("R64")
            path.write_bytes(study.canonical(changed))
            with self.assertRaises(ValueError):
                study.read_frozen_selection(path, pin)
            with self.assertRaises(ValueError):
                study.read_frozen_selection(path, hashlib.sha256(path.read_bytes()).hexdigest())

    def test_original_source_tampering_is_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            for name in study.SOURCE_HASHES:
                (Path(temp) / name).write_text("# substituted\n")
            with self.assertRaises(ValueError):
                study.reference(temp)


if __name__ == "__main__":
    unittest.main()
