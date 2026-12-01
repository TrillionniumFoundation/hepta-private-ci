"""Keep immutable Git inventories while enforcing current workflow consumers."""

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).with_name("hepta-docs.py")
SPEC = importlib.util.spec_from_file_location("historical_workflow_verifier", SOURCE)
VERIFIER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VERIFIER)
DELETED = ".github/workflows/retired-audit-fixture.yml"


class HistoricalWorkflowReferences(unittest.TestCase):
    def check_document(self, content, *, folder="qualification", suffix=".json"):
        with tempfile.TemporaryDirectory(
            prefix="hepta-historical-workflow-"
        ) as directory:
            root = Path(directory)
            target = root / folder / ("inventory" + suffix)
            target.parent.mkdir(parents=True)
            target.write_text(content, encoding="utf-8")
            for rel in VERIFIER.WORKFLOW_REFERENCE_SCRIPTS:
                script = root / rel
                script.parent.mkdir(parents=True, exist_ok=True)
                script.write_text("", encoding="utf-8")
            with patch.object(VERIFIER, "ROOT", root):
                VERIFIER.verify_exact_workflow_references()

    def marker(self):
        return {
            "1" * 40: {"commit": "2" * 40, "blob_sha256": "3" * 64, "path": DELETED}
        }

    def ledger(self):
        return [
            {
                "oid": "1" * 40,
                "commit": "2" * 40,
                "sha256": "3" * 64,
                "type": "blob",
                "nbytes": 42,
                "path": DELETED,
                "marker": False,
            }
        ]

    def test_both_pinned_inventory_formats_keep_deleted_paths(self):
        for value in (self.marker(), self.ledger()):
            with self.subTest(format=type(value).__name__):
                self.check_document(json.dumps(value))

    def test_same_path_as_live_reference_in_same_file_still_fails(self):
        for value in (self.marker(), self.ledger()):
            with self.subTest(format=type(value).__name__):
                content = json.dumps({"history": value, "current_workflow": DELETED})
                with self.assertRaisesRegex(SystemExit, "current_workflow"):
                    self.check_document(content)

    def test_current_canonical_docs_do_not_get_an_inventory_exception(self):
        with self.assertRaisesRegex(SystemExit, "stale exact workflow references"):
            self.check_document(json.dumps(self.marker()), folder="docs")

    def test_unpinned_or_malformed_history_is_rejected(self):
        for field, replacement in (
            ("commit", "main"),
            ("commit", "0" * 40),
            ("commit", "2" * 39),
            ("blob_sha256", ""),
            ("blob_sha256", "3" * 63),
        ):
            with self.subTest(field=field, replacement=replacement):
                value = self.marker()
                value["1" * 40][field] = replacement
                with self.assertRaisesRegex(
                    SystemExit, "stale exact workflow references"
                ):
                    self.check_document(json.dumps(value))
        value = {"not-an-object-id": self.marker()["1" * 40]}
        with self.assertRaisesRegex(SystemExit, "stale exact workflow references"):
            self.check_document(json.dumps(value))

    def test_ledger_requires_a_bounded_blob_record_with_valid_identity(self):
        for field, replacement in (
            ("oid", "short"),
            ("type", "tree"),
            ("nbytes", -1),
            ("nbytes", True),
            ("marker", "false"),
            ("sha256", "x" * 64),
        ):
            with self.subTest(field=field, replacement=replacement):
                value = self.ledger()
                value[0][field] = replacement
                with self.assertRaisesRegex(
                    SystemExit, "stale exact workflow references"
                ):
                    self.check_document(json.dumps(value))

    def test_extra_fields_do_not_turn_live_records_into_history(self):
        value = self.marker()
        value["1" * 40]["consumer"] = True
        with self.assertRaisesRegex(SystemExit, "stale exact workflow references"):
            self.check_document(json.dumps(value))

    def test_duplicate_or_malformed_json_does_not_bypass_check(self):
        record = json.dumps(self.marker())
        duplicated = record.replace('"path": ', '"path": "ignored", "path": ')
        for content in (duplicated, record[:-1]):
            with self.subTest(content=content[-40:]):
                with self.assertRaisesRegex(
                    SystemExit, "stale exact workflow references"
                ):
                    self.check_document(content)

    def test_non_json_numeric_constants_do_not_receive_an_exception(self):
        for constant in ("NaN", "Infinity", "-Infinity"):
            content = (
                '{"history": '
                + json.dumps(self.marker())
                + ', "invalid": '
                + constant
                + "}"
            )
            with self.subTest(constant=constant):
                with self.assertRaisesRegex(
                    SystemExit, "stale exact workflow references"
                ):
                    self.check_document(content)

    def test_history_fields_do_not_exempt_markdown_or_other_values(self):
        for content in (json.dumps(self.marker()), "Old commit 222: " + DELETED):
            with self.assertRaisesRegex(SystemExit, "stale exact workflow references"):
                self.check_document(content, suffix=".md")
        value = self.marker()
        value["1" * 40]["path"] = "see " + DELETED
        with self.assertRaisesRegex(SystemExit, "stale exact workflow references"):
            self.check_document(json.dumps(value))

    def formatter_record(self):
        return {
            "source_commit": "2" * 40,
            "ci_job": 142525172858,
            "prettier": "3.5.3",
            "scope": "Historical workflow formatting check",
            "before_exit": 1,
            "after_exit": 0,
            "workflow_files": [
                {
                    "path": DELETED,
                    "before_sha256": "3" * 64,
                    "after_sha256": "4" * 64,
                    "parsed_yaml_identical": True,
                }
            ],
            "changes": "Whitespace only",
        }

    def test_pinned_formatter_record_keeps_its_historical_path(self):
        self.check_document(json.dumps(self.formatter_record()))

    def test_formatter_other_values_and_keys_remain_current(self):
        value = self.formatter_record()
        value["changes"] = DELETED
        with self.assertRaisesRegex(SystemExit, "JSON /changes"):
            self.check_document(json.dumps(value))
        value = self.formatter_record()
        value["broader_local_check"] = {DELETED: "current"}
        with self.assertRaisesRegex(SystemExit, "broader_local_check"):
            self.check_document(json.dumps(value))

    def test_formatter_requires_original_complete_top_level_binding(self):
        for field, replacement in (
            ("source_commit", "main"),
            ("source_commit", "0" * 40),
            ("ci_job", True),
            ("ci_job", 0),
            ("prettier", "latest"),
            ("before_exit", 0),
            ("before_exit", True),
            ("after_exit", True),
            ("after_exit", 1),
            ("scope", ""),
        ):
            with self.subTest(field=field, replacement=replacement):
                value = self.formatter_record()
                value[field] = replacement
                with self.assertRaisesRegex(SystemExit, "stale exact workflow"):
                    self.check_document(json.dumps(value))
        value = self.formatter_record()
        del value["source_commit"]
        for document in (value, {"history": self.formatter_record()}):
            with self.assertRaisesRegex(SystemExit, "stale exact workflow"):
                self.check_document(json.dumps(document))

    def test_formatter_requires_unique_complete_record_identities(self):
        for field, replacement in (
            ("before_sha256", "0" * 64),
            ("after_sha256", "x" * 64),
            ("parsed_yaml_identical", 1),
            ("parsed_yaml_identical", False),
            ("path", "see " + DELETED),
        ):
            with self.subTest(field=field, replacement=replacement):
                value = self.formatter_record()
                value["workflow_files"][0][field] = replacement
                with self.assertRaisesRegex(SystemExit, "stale exact workflow"):
                    self.check_document(json.dumps(value))
        for extra in ("duplicate", "field", "oversize"):
            value = self.formatter_record()
            row = value["workflow_files"][0]
            if extra == "duplicate":
                value["workflow_files"].append(dict(row))
            elif extra == "field":
                row["consumer"] = "live"
            else:
                value["workflow_files"] = [dict(row) for _ in range(129)]
            with self.assertRaisesRegex(SystemExit, "stale exact workflow"):
                self.check_document(json.dumps(value))

    def test_formatter_does_not_exempt_docs_or_markdown(self):
        content = json.dumps(self.formatter_record())
        for options in ({"folder": "docs"}, {"suffix": ".md"}):
            with self.assertRaisesRegex(SystemExit, "stale exact workflow"):
                self.check_document(content, **options)

    def test_formatter_malformed_json_never_gets_an_exception(self):
        content = json.dumps(self.formatter_record())
        duplicate = content.replace('"path": ', '"path": "ignored", "path": ')
        invalid_constant = content.replace('"ci_job": 142525172858', '"ci_job": NaN')
        for invalid in (duplicate, invalid_constant, content[:-1]):
            with self.assertRaisesRegex(SystemExit, "stale exact workflow"):
                self.check_document(invalid)


if __name__ == "__main__":
    unittest.main()
