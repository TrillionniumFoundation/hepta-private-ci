"""Retained controls for attempted work and partial timing on real exceptions."""
from fractions import Fraction as F
import json
import os
from pathlib import Path
import tempfile
import unittest

from .qualify import Journal, compare_fixed_points, durable_json
from .reference import AffineEndpoint, FunctionalBirth


class JournalControls(unittest.TestCase):
    def setUp(self):
        output = os.environ.get("HEPTA_BIRTH_JOURNAL_EVIDENCE")
        self.temporary = None
        if output:
            self.directory = Path(output)/self._testMethodName
            self.directory.mkdir(parents=True, exist_ok=False)
        else:
            self.temporary = tempfile.TemporaryDirectory()
            self.directory = Path(self.temporary.name)
        self.path = self.directory/"EVENTS.jsonl"
        self.journal = Journal(self.path)
        old = AffineEndpoint(((F(0),),), (F(0),), (F(1),), F(0))
        new = AffineEndpoint(((F(0),),), (F(1, 2),), (F(1),), F(0))
        self.birth = FunctionalBirth(old, new, ())
        self.vector_function_calls = 0

    def tearDown(self):
        self.journal.finish_interrupted_phase()
        durable_json(self.directory/"CASE.json",
                     dict(work=self.journal.snapshot(), phases=self.journal.phases,
                          vector_function_calls=self.vector_function_calls, native_calls=0))
        self.journal.close()
        if self.temporary is not None:
            self.temporary.cleanup()

    def test_comparison_failure_retains_prior_attempt_and_partial_phase(self):
        journal, path, birth = self.journal, self.path, self.birth

        class FailingDrift:
            old = birth.old

            def drift(self, first, second):
                last = json.loads(path.read_text().splitlines()[-1])
                if last["event"] != "request" or last["data"]["kind"] != "fixed_point_pair_check":
                    raise AssertionError("actual comparison began before its durable request")
                raise ArithmeticError("actual_drift_failure")

        journal.start_phase("fixed_point_pair_comparisons")
        try:
            with self.assertRaisesRegex(ArithmeticError, "actual_drift_failure"):
                journal.call("fixed_point_pair_check", dict(first=0, second=1),
                             lambda: compare_fixed_points(FailingDrift(), (F(0),), (F(1),),
                                                          (F(0),), (F(1, 2),), 0, 1))
        finally:
            journal.finish_interrupted_phase()
        self.assertEqual(journal.snapshot()["fixed_point_pair_check"],
                         dict(attempted=1, returned=0, unfinished_internal_work=None))
        phase = journal.phases["fixed_point_pair_comparisons"]
        self.assertFalse(phase["complete"])
        self.assertGreater(phase["wall_ns"], 0)
        self.assertGreater(phase["process_cpu_ns"], 0)
        self.assertIsNone(journal.active_phase)
        self.assertFalse(any(json.loads(line)["event"] == "returned"
                             for line in path.read_text().splitlines()))

    def test_successful_exact_comparison_has_one_real_return_and_complete_phase(self):
        phase = self.journal.start_phase("fixed_point_pair_comparisons")
        result = self.journal.call(
            "fixed_point_pair_check", dict(first=0, second=1),
            lambda: compare_fixed_points(self.birth, (F(0),), (F(1),), (F(0),), (F(1, 2),), 0, 1))
        self.journal.finish_phase("fixed_point_pair_comparisons", phase)
        self.assertEqual(result, dict(first=0, second=1, distance=F(1, 2), bound=F(1, 2), passed=True))
        self.assertEqual(self.journal.snapshot()["fixed_point_pair_check"],
                         dict(attempted=1, returned=1, unfinished_internal_work=0))
        self.assertTrue(self.journal.phases["fixed_point_pair_comparisons"]["complete"])


if __name__ == "__main__":
    unittest.main()
