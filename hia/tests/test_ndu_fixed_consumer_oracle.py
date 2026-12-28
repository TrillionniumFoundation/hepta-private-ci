"""Reject receipt-schema drift while comparing every original solver field."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ndu_fixed_consumer_oracle import require_preference_trace


class PreferenceConsumerTraceTests(unittest.TestCase):
    def setUp(self):
        self.receipt = (
            'NduSolverIterationReceipt { '
            'subject_id: StableId(BoundedText("preference-native-consumer")), '
            'subject_class: Domain, iteration: 1, predecessor_revision: Revision(1), '
            'next_revision: Revision(2), residual_raw: 4096, projection_count: 0, '
            'state_digest: Digest32("' + "1" * 64 + '") }'
        )
        self.current_receipt = self.receipt[:-2] + ", source: None }"
        self.original = "case\tOk((original-state, original-termination, [" + self.receipt + "]))"
        self.current = "case\tOk((original-state, original-termination, [" + self.current_receipt + "]))"

    def test_requires_one_absent_source_per_original_receipt(self):
        self.assertEqual(require_preference_trace(self.original, self.current, 0), 1)
        original = self.original.replace(self.receipt, self.receipt + ", " + self.receipt)
        current = self.current.replace(
            self.current_receipt, self.current_receipt + ", " + self.current_receipt)
        self.assertEqual(require_preference_trace(original, current, 1), 2)
        self.assertEqual(require_preference_trace("case\tErr(InvalidEta)", "case\tErr(InvalidEta)", 2), 0)
        self.assertEqual(require_preference_trace("case\tOk((state, termination, []))",
                                                 "case\tOk((state, termination, []))", 3), 0)

    def test_rejects_missing_extra_and_nonempty_current_provenance(self):
        variants = [
            self.original,
            self.current.replace("source: None", "source: Some(SolverSourceV1 { context_digest: 0 })"),
            self.current.replace("source: None", "source: None, source: None"),
            self.current.replace("source: None", "source: None, unknown: 0"),
            self.current.replace(", source: None", ", source: null"),
        ]
        for current in variants:
            with self.subTest(current=current), self.assertRaises(RuntimeError):
                require_preference_trace(self.original, current, 4)

    def test_rejects_changes_to_every_original_field_and_surrounding_result(self):
        variants = (
            ('"preference-native-consumer"', '"different-subject"'),
            ("subject_class: Domain", "subject_class: Agent"),
            ("iteration: 1", "iteration: 2"),
            ("predecessor_revision: Revision(1)", "predecessor_revision: Revision(2)"),
            ("next_revision: Revision(2)", "next_revision: Revision(3)"),
            ("residual_raw: 4096", "residual_raw: 4095"),
            ("projection_count: 0", "projection_count: 1"),
            ("1" * 64, "2" * 64),
            ("original-state", "changed-state"),
            ("original-termination", "changed-termination"),
            ("case\t", "different-case\t"),
        )
        for before, after in variants:
            with self.subTest(field=before), self.assertRaises(RuntimeError):
                require_preference_trace(self.original, self.current.replace(before, after), 5)

    def test_rejects_unknown_or_incomplete_original_receipt_schema(self):
        variants = [
            self.original.replace("subject_class: Domain, ", ""),
            self.original.replace("state_digest:", "digest:"),
            self.original.replace('") }', '"), unknown: 0 }'),
            self.original.replace("iteration: 1, ", "iteration: 1, iteration: 1, "),
            self.original.replace("subject_class: Domain", "subject_class: Unknown"),
        ]
        for original in variants:
            with self.subTest(original=original), self.assertRaises(RuntimeError):
                require_preference_trace(original, original, 6)

    def test_rejects_changed_error_and_missing_receipt(self):
        with self.assertRaises(RuntimeError):
            require_preference_trace("case\tErr(InvalidEta)", "case\tErr(Arithmetic)", 7)
        with self.assertRaises(RuntimeError):
            require_preference_trace(self.original, "case\tOk((original-state, original-termination, []))", 8)


if __name__ == "__main__":
    unittest.main()
