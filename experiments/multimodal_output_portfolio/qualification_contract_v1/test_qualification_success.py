"""Authored SOURCE_ONLY cases; no tests have been executed."""
import unittest

from qualification_success import CONTRACTS
from qualification_success import require_scientific_success


class QualificationSuccessTests(unittest.TestCase):
    def admit(self, stage, report, key=None, producer=None):
        return require_scientific_success(
            stage, report, CONTRACTS[stage][0] if producer is None else producer, key,
        )

    def test_range_uses_passed_and_exact_schema(self):
        report = {"schema": CONTRACTS["range"][1], "passed": True}
        self.assertEqual(self.admit("range", report), "passed")

    def test_enclosure_uses_all_passed(self):
        report = {"schema": CONTRACTS["enclosure"][1], "all_passed": True}
        self.assertEqual(self.admit("enclosure", report), "all_passed")

    def test_wrong_success_field_does_not_pass(self):
        with self.assertRaises(ValueError):
            self.admit("range", {"schema": CONTRACTS["range"][1], "all_passed": True})

    def test_override_cannot_select_unrelated_true_field(self):
        with self.assertRaises(ValueError):
            self.admit("range", {"schema": CONTRACTS["range"][1],
                                 "passed": False, "other": True}, "other")

    def test_unknown_and_missing_schema_are_rejected(self):
        for report in ({"passed": True}, {"schema": "unknown", "passed": True}):
            with self.subTest(report=report), self.assertRaises(ValueError):
                self.admit("range", report)

    def test_unknown_stage_or_producer_is_rejected(self):
        with self.assertRaises(ValueError):
            require_scientific_success("unknown", {"passed": True}, "0" * 64)
        with self.assertRaises(ValueError):
            self.admit("range", {"schema": CONTRACTS["range"][1], "passed": True},
                       producer="0" * 64)

    def test_false_missing_and_integer_one_are_rejected(self):
        for report in ({}, {"passed": False}, {"passed": 1}):
            report["schema"] = CONTRACTS["range"][1]
            with self.subTest(report=report), self.assertRaises(ValueError):
                self.admit("range", report)

    def test_legacy_absence_is_only_for_explicit_frozen_producer(self):
        self.assertEqual(self.admit("stationary_enclosure", {"passed": True}), "passed")
        with self.assertRaises(ValueError):
            self.admit("stationary_enclosure", {"schema": None, "passed": True})


if __name__ == "__main__":
    unittest.main()
