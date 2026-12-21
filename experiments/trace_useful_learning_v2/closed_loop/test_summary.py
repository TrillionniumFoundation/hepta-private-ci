"""Published summaries must agree with the independently replayed evidence."""

from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import unittest

from verify import check_summary


class SummaryTests(unittest.TestCase):
    def setUp(self):
        self.studies = [{
            "base": {"metrics": {"success": {"decimal": 0.25}}},
            "methods": {
                "extra_expert": {"metrics": {"success": {"decimal": 0.25}},
                                 "trials": [{"accepted": False}, {"accepted": False}]},
                "learner_visited": {"metrics": {"success": {"decimal": 1.0}},
                                    "trials": [{"accepted": True}, {"accepted": False}]},
            },
        }]
        self.summary = {
            "studies": 1, "cpu_seconds": 0.1, "wall_seconds": 0.2,
            "base_success": [0.25],
            "methods": {"extra_expert": {"success": [0.25], "accepted": 0},
                        "learner_visited": {"success": [1.0], "accepted": 1}},
        }

    def test_accepts_summary_matching_replay(self):
        check_summary(self.summary, self.studies)

    def test_optimized_python_cannot_disable_verification(self):
        result = subprocess.run(
            [sys.executable, "-O", str(Path(__file__).with_name("verify.py")), "unused"],
            capture_output=True, text=True, check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("verification requires Python assertions", result.stderr)

    def test_rejects_changed_success_or_candidate_count(self):
        for field, value in (("success", [1.0]), ("accepted", 1)):
            with self.subTest(field=field):
                changed = deepcopy(self.summary)
                changed["methods"]["extra_expert"][field] = value
                with self.assertRaises(ValueError):
                    check_summary(changed, self.studies)

    def test_rejects_missing_seed_or_method(self):
        changed = deepcopy(self.summary)
        changed["base_success"] = []
        with self.assertRaises(ValueError):
            check_summary(changed, self.studies)
        changed = deepcopy(self.summary)
        del changed["methods"]["extra_expert"]
        with self.assertRaises(ValueError):
            check_summary(changed, self.studies)

    def test_rejects_nonfinite_or_negative_runtime(self):
        for value in (float("nan"), float("inf"), -1, True):
            with self.subTest(value=value):
                changed = deepcopy(self.summary)
                changed["wall_seconds"] = value
                with self.assertRaises(ValueError):
                    check_summary(changed, self.studies)


if __name__ == "__main__":
    unittest.main()
