from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from .model_protocol import Journal, LIMITS
from .software_runner import run


class SoftwareRunnerTests(unittest.TestCase):
    def test_model_load_failure_keeps_the_full_planned_denominator(self):
        with tempfile.TemporaryDirectory() as temporary:
            with patch("experiments.verification_cell_verify1.software_runner.SoftwareBackend", side_effect=RuntimeError("unit load failure")):
                result = run(Path(temporary)/"out", "unused", "a"*64)
            self.assertEqual((result["status"], result["planned_cases"], result["observed_cases"],
                              result["failed_cases"], result["not_run_cases"]), ("FAILED", 180, 0, 0, 180))
            self.assertEqual(result["counters"]["forward_passes"], 0)

    def test_operation_budget_is_frozen_and_failed_reservations_do_not_spend(self):
        with tempfile.TemporaryDirectory() as temporary:
            limits = {**LIMITS, "assessments": 2}
            with self.assertRaises(ValueError):
                Journal(Path(temporary)/"bad", {"limits": LIMITS}, limits)
            self.assertFalse((Path(temporary)/"bad").exists())
            journal = Journal(Path(temporary)/"valid", {"limits": limits}, limits)
            journal.consume(assessments=2)
            with self.assertRaises(RuntimeError):
                journal.consume(assessments=1, forward_passes=1)
            self.assertEqual(journal.counters, dict(assessments=2, forward_passes=0, input_tokens=0))


if __name__ == "__main__":
    unittest.main()
