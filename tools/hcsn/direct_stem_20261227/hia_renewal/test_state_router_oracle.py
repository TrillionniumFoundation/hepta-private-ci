"""Independent oracle and real-file publication checks; no full registered run."""
from dataclasses import replace
from fractions import Fraction as F
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from . import state_router as router
from . import state_router_oracle as oracle
from .qualify_state_router import RouterJournal, finish_checked


class IndependentOracleTests(unittest.TestCase):
    def setUp(self):
        self.version = router.prepared_version()
        self.state = ((0, router.Q), (router.Q, 0), (router.Q//3, router.Q//7),
                      (router.Q//2, router.Q//2))

    def test_alternating_reduction_and_probability_rounding(self):
        midpoint = ((router.Q//2, router.Q//2),)*4
        flat = (tuple(F(0) for _ in range(8)),)*2
        row = replace(self.version.rows[0], features=flat)
        half = oracle.probability(row, midpoint)
        self.assertEqual((half.lower, half.upper, half.word), (F(1, 2), F(1, 2), router.Q//2))
        for gap in (F(-8), F(-1, 4), F(1, 4), F(8)):
            candidate = replace(row, biases=(gap/2, -gap/2))
            independent = oracle.probability(candidate, midpoint)
            actual = router.probability_word(candidate, midpoint)
            self.assertEqual(actual.word, independent.word)
            self.assertLessEqual(max(actual.lower, independent.lower), min(actual.upper, independent.upper))
            self.assertEqual(independent.squarings, 3 if abs(gap) == 8 else 0)

    def test_real_profile_and_forged_probability(self):
        result = router.evaluate(self.version, self.state)
        checked = oracle.inspect(self.version, self.state, result, router.EPSILON)
        self.assertLessEqual(checked["physical_error_upper"], router.EPSILON)
        forged = replace(result, probabilities=(
            replace(result.probabilities[0], word=result.probabilities[0].word+1),)+result.probabilities[1:])
        with self.assertRaisesRegex(ArithmeticError, "independent_probability_word"):
            oracle.inspect(self.version, self.state, forged, router.EPSILON)

    def test_forged_output_is_refused_by_continuous_map_oracle(self):
        result = router.evaluate(self.version, self.state)
        words = ((result.words[0][0]+64, result.words[0][1]),)+result.words[1:]
        with self.assertRaisesRegex(ArithmeticError, "independent_physical_error"):
            oracle.inspect(self.version, self.state, replace(result, words=words), router.EPSILON)

    def test_complete_journal_finishes(self):
        with tempfile.TemporaryDirectory() as name:
            journal = RouterJournal(name)
            journal.append("fixture", dict(native_calls=0, value=F(1, 3)))
            result = finish_checked(journal, "scientific_checks_completed")
            self.assertTrue(result["closed"] and result["complete"])
            self.assertEqual(result["durable_records"], 2)

    def test_identical_path_replacement_after_final_open_is_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            journal = RouterJournal(name)
            journal.append("fixture", dict(native_calls=0))
            original_fdopen, reads = os.fdopen, []
            def controlled(fd, mode):
                handle = original_fdopen(fd, mode)
                reads.append(fd)
                if len(reads) == 2:
                    path = Path(name)/"EVENTS.jsonl"
                    saved = path.with_name("ORIGINAL.jsonl")
                    os.replace(path, saved)
                    with path.open("xb") as replacement:
                        replacement.write(saved.read_bytes())
                        replacement.flush()
                        os.fsync(replacement.fileno())
                return handle
            with patch("os.fdopen", side_effect=controlled):
                with self.assertRaisesRegex(RuntimeError, "replaced or changed"):
                    finish_checked(journal, "scientific_checks_completed")
            self.assertEqual(len(reads), 2)
            self.assertTrue((Path(name)/"ORIGINAL.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
