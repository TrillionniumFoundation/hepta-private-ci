"""SOURCE ONLY: exact selector boundaries; this is not a model/path test."""
import unittest
from at_q52_control import (Q52, EMIT, CONTINUE_I, counts_for_refined_token,
                            select_existing_at_ticket, decision_record)


class FixedAtQ52Tests(unittest.TestCase):
    def test_all_visible_tokens_four_ticket_boundaries(self):
        for token in range(10):
            for ticket in (0, EMIT - 1, EMIT, Q52 - 1):
                expected = 0 if token >= 5 or ticket < EMIT else 2
                self.assertEqual(select_existing_at_ticket(token, ticket), expected)
                record = decision_record(token, ticket)
                self.assertEqual(record["selected"], expected)
                self.assertIsNone(record["physical_selector_cost"])

    def test_fixed_counts_and_zero_middle_support(self):
        self.assertEqual(EMIT + CONTINUE_I, Q52)
        for token in range(10):
            counts = counts_for_refined_token(token)
            self.assertEqual(sum(counts), Q52)
            self.assertEqual(counts[1], 0)
            self.assertEqual(counts[2], CONTINUE_I if token < 5 else 0)

    def test_bad_token_rejected(self):
        for token in (True, False, -1, 10, 5.0, "5", None):
            with self.assertRaisesRegex(ValueError, "^at_control_observed_token$"):
                counts_for_refined_token(token)

    def test_bad_ticket_rejected(self):
        for ticket in (True, False, -1, Q52, 0.0, "0", None):
            with self.assertRaisesRegex(ValueError, "^at_control_uint52_ticket$"):
                select_existing_at_ticket(0, ticket)


if __name__ == "__main__":
    unittest.main()

