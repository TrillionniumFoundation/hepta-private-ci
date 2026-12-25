"""Keep the two historical checker input contracts explicit."""

import copy
import unittest
from unittest import mock

import capability_gate as current_capability
import capability_gate_source16d_v1 as source_capability
import cohort_firewall as current_cohort
import cohort_firewall_source16d_v1 as source_cohort
from test_cohort_firewall import image


class Source16dCheckerProfileTests(unittest.TestCase):
    def test_current_historical_identity_is_not_silently_replaced(self):
        original = image(120)
        wrapper = {
            "schema": "hepta.ndu.historical-exclusions.v1",
            "source_sample": {"images": [original]},
        }
        before = copy.deepcopy(wrapper)
        current = current_cohort.load_sources(wrapper, "history", historical=True)
        self.assertEqual(len(current), 1)
        with self.assertRaisesRegex(
            source_cohort.CohortContractError, "invalid original image_id"
        ):
            source_cohort.load_sources(wrapper, "history", historical=True)
        self.assertEqual(wrapper, before)
        explicit = copy.deepcopy(wrapper)
        explicit["source_sample"]["images"][0]["image_id"] = 120
        self.assertEqual(
            len(source_cohort.load_sources(explicit, "history", historical=True)), 1
        )

    def test_current_journal_row_bound_does_not_use_the_source_parser(self):
        raw = b'{}\n{}\n'
        with mock.patch.object(current_capability, "MAX_EPISODE_ROWS", 1):
            with self.assertRaises(current_capability.EvidenceError):
                current_capability._load_rows(raw)
        self.assertEqual(source_capability._rows_from_snapshot(raw), [{}, {}])

    def test_source_checker_uses_its_own_reader_and_error_domain(self):
        self.assertIsNot(
            current_cohort.CohortContractError, source_cohort.CohortContractError
        )
        self.assertIs(
            source_capability.read_bounded_bytes, source_cohort.read_bounded_bytes
        )
        self.assertIs(
            source_capability.decode_unambiguous_json,
            source_cohort.decode_unambiguous_json,
        )
        self.assertIs(
            current_capability.decode_unambiguous_json,
            current_cohort.decode_unambiguous_json,
        )


if __name__ == "__main__":
    unittest.main()
