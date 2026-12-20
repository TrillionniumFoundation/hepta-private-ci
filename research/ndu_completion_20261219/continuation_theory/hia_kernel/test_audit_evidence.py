"""Integrity tests for the local evidence reader; these do not execute the HIA kernel."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import audit_evidence as audit


class EvidenceIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.here = patch.object(audit, "HERE", self.root)
        self.here.start()

    def tearDown(self):
        self.here.stop()
        self.temporary.cleanup()

    def artifact(self, text):
        return {"id": "retained-fixture", "sha256": audit.digest(text.encode()),
                "uri": "hia://artifacts/retained-fixture"}

    def page(self, index, content, artifact, cursor, suffix="", kind="measurements"):
        envelope = {"status": "completed", "result": {
            "artifact": artifact, "encoding": "utf8", "content": content,
            "next_cursor": cursor}}
        (self.root/f"{kind}_part0_page{index}{suffix}.json").write_text(json.dumps(envelope))

    def test_truncated_number_is_not_a_complete_field_or_array_item(self):
        fields, complete = audit.prefix_fields('{"duration":12')
        self.assertEqual(fields, {})
        self.assertFalse(complete)
        self.assertEqual(audit.prefix_array_items('{"entries":[1,12', "entries"), ([1], False))

    def test_only_delimited_array_elements_are_retained(self):
        prefix = '{"context":{},"entries":[{"sequence":1},{"sequence":2},{"sequence":'
        rows, complete = audit.prefix_array_items(prefix, "entries")
        self.assertEqual(rows, [{"sequence": 1}, {"sequence": 2}])
        self.assertFalse(complete)

    def test_trailing_comma_is_rejected(self):
        with self.assertRaises((AssertionError, json.JSONDecodeError)):
            audit.prefix_fields('{"duration":12,}')
        with self.assertRaises(AssertionError):
            audit.prefix_array_items('{"entries":[1,]}', "entries")

    def test_two_pages_verify_the_whole_bytes(self):
        text = '{"context":{"id":"c"},"entries":[]}'
        artifact = self.artifact(text)
        self.page(0, text[:19], artifact, "issued-cursor")
        self.page(1, text[19:], artifact, None)
        fields, recovery, retained = audit.pages(0, artifact)
        self.assertEqual(fields, json.loads(text))
        self.assertEqual(retained, text)
        self.assertTrue(recovery["whole_artifact_sha256_verified"])
        self.assertIsNone(recovery["missing_page_index"])

    def test_a_missing_middle_page_cannot_be_closed_by_a_tail(self):
        text = '{"context":{"id":"c"},"entries":[]}'
        artifact = self.artifact(text)
        self.page(0, text[:19], artifact, "issued-cursor")
        self.page(2, text[19:], artifact, None)
        _, recovery, retained = audit.pages(0, artifact)
        self.assertEqual(retained, text[:19])
        self.assertFalse(recovery["whole_artifact_sha256_verified"])
        self.assertEqual(recovery["missing_page_index"], 1)
        self.assertEqual(recovery["orphaned_completed_page_indices"], [2])

    def test_conflicting_duplicate_page_is_rejected(self):
        artifact = self.artifact('{}')
        self.page(0, '{}', artifact, None)
        self.page(0, '[]', artifact, None, "_recovered")
        with self.assertRaises(AssertionError):
            audit.pages(0, artifact)

    def test_matching_json_without_the_bound_whole_digest_is_rejected(self):
        artifact = self.artifact('{"original":true}')
        self.page(0, '{"original":false}', artifact, None)
        with self.assertRaises(AssertionError):
            audit.pages(0, artifact)

    def test_extra_page_after_a_terminal_page_is_rejected(self):
        artifact = self.artifact('{}')
        self.page(0, '{}', artifact, None)
        self.page(1, '', artifact, None)
        with self.assertRaises(AssertionError):
            audit.pages(0, artifact)

    def test_artifact_identity_mismatch_is_rejected(self):
        artifact = self.artifact('{}')
        self.page(0, '{}', dict(artifact, id="other"), None)
        with self.assertRaises(AssertionError):
            audit.pages(0, artifact)

    def test_cost_duration_requires_an_exact_unsigned_decimal_string(self):
        for value in (-1, True, "-1", "1.0", "1e3", " 1", "01"):
            with self.subTest(value=value), self.assertRaises(AssertionError):
                audit.unsigned_decimal(value)
        self.assertEqual(audit.unsigned_decimal(str(2**64-1)), 2**64-1)

    def test_cost_prefix_keeps_repeated_requests_and_separates_other_contexts(self):
        context = {"id": "c", "sha256": "bound-context"}
        rows = [{"sequence": sequence, "request_id": "same-observed-request",
                 "context_id": owner, "tool": "hia_read", "status": "completed",
                 "wall_ns": str(duration), "details": {}}
                for sequence, owner, duration in [(1, None, 17), (3, "c", 19), (7, "c", 23)]]
        text = json.dumps({"context": context, "context_tool_wall_ns_before_evaluation": "42",
                           "entries": rows}, separators=(",", ":"))
        artifact = self.artifact(text)
        self.page(0, text, artifact, None, kind="cost_ledger")
        inspection = audit.inspect_cost_prefix(0, artifact, context)
        self.assertEqual(inspection["complete_prefix_entries_checked"], 3)
        self.assertEqual(inspection["prefix_entry_wall_ns_all_contexts"], "59")
        self.assertEqual(inspection["prefix_entry_wall_ns_exact_context"], "42")
        self.assertEqual(inspection["prefix_exact_context_tool_counts"], {"hia_read:completed": 2})
        self.assertFalse(inspection["context_cost_reconciled"])
        self.assertFalse(inspection["external_costs_known"])
        self.assertEqual(inspection["reconciliation_status"],
                         "full_bytes_recovered_schema_reconciliation_pending")
        with self.assertRaises(AssertionError):
            audit.inspect_cost_prefix(0, artifact, dict(context, id="other"))


if __name__ == "__main__":
    unittest.main()
