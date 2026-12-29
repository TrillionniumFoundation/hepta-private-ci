"""Receipt classification must not waive legacy documents or qualify failures."""

from contextlib import redirect_stdout
from copy import deepcopy
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hepta_legacy_documents import native_terminal_receipt

SPEC = importlib.util.spec_from_file_location(
    "hepta_legacy_document_checker", Path(__file__).with_name("hepta-docs.py")
)
DOCS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DOCS)
REPOSITORY = Path(__file__).resolve().parents[1]
SYSTEM = DOCS.load("docs/governance/DOCUMENT_SYSTEM.json")


def receipt(state="succeeded"):
    return {
        "at_unix_ms": 1798495139751,
        "audit_recorded": True,
        "automatic_retry": False,
        "cancelled": state == "cancelled",
        "exit_code": 0 if state == "succeeded" else 1,
        "job_id": "fixture-job",
        "launch_nonce": "0" * 32,
        "log_bytes": {name: {"seen": 4, "stored": 4} for name in ("stdout", "stderr")},
        "log_errors": {"stdout": None, "stderr": None},
        "log_synced": {"stdout": True, "stderr": True},
        "log_truncated": {"stdout": False, "stderr": False},
        "output_complete": True,
        "output_durable": True,
        "state": state,
        "terminal_publication_confirmed": True,
        "terminal_publication_protocol": 1,
        "timed_out": state == "timed_out",
    }


class LegacyDocumentTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.system = deepcopy(SYSTEM)
        root_patch = patch.object(DOCS, "ROOT", self.root)
        root_patch.start()
        self.addCleanup(root_patch.stop)
        self.path = "jobs/QUALIFICATION_STATUS.json"

    def write(self, path, value):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(
            value if isinstance(value, bytes) else json.dumps(value).encode()
        )
        return target

    def assert_paths(self, paths, matches):
        if matches:
            with self.assertRaisesRegex(SystemExit, "legacy paths"):
                DOCS.verify_legacy(self.system, paths)
        else:
            DOCS.verify_legacy(self.system, paths)
        output = io.StringIO()
        with (
            patch.object(DOCS, "load", return_value=self.system),
            patch.object(DOCS, "tracked", return_value=paths),
            redirect_stdout(output),
        ):
            code = DOCS.inventory()
        self.assertEqual(code, 1 if matches else 0)
        self.assertEqual(
            json.loads(output.getvalue()),
            {
                "schema": "hepta.legacy-development-inventory.v2",
                "count": len(matches),
                "matches": matches,
            },
        )

    def assert_rejected(self, path=None, rule="versioned-development-plan"):
        path = path or self.path
        self.assert_paths([path], [{"path": path, "rule": rule}])

    def test_terminal_outcomes_and_names_have_same_record_category(self):
        names = [self.path, "output/PACKAGING_STATUS.json", "output/ROADMAP_v3.JSON"]
        for state in ("succeeded", "failed", "cancelled", "timed_out"):
            with self.subTest(state=state):
                for name in names:
                    self.write(name, receipt(state))
                    self.assertTrue(native_terminal_receipt(self.root, name))
                self.assert_paths(names, [])

    def test_incomplete_failed_observation_is_not_filtered_out(self):
        value = receipt("failed")
        for key in (
            "output_complete",
            "output_durable",
            "terminal_publication_confirmed",
            "audit_recorded",
        ):
            value[key] = False
        value["log_bytes"]["stderr"]["stored"] = 2
        value["log_errors"]["stderr"] = "write failed"
        value["log_synced"]["stderr"] = False
        value["log_truncated"]["stderr"] = True
        self.write(self.path, value)
        self.assert_paths([self.path], [])
        self.assertEqual(json.loads((self.root / self.path).read_bytes()), value)

    def test_renamed_plan_digest_and_consumer_claim_do_not_establish_contract(self):
        plan = {
            "schema": "development-plan.v1",
            "phases": ["next release"],
            "job_id": "fixture-job",
            "sha256": "0" * 64,
            "code_consumer": "claimed.py",
        }
        for name in (self.path, "records/ROADMAP.json", "records/MASTER_PLAN_v2.json"):
            with self.subTest(path=name):
                self.write(name, plan)
                self.assert_rejected(name)
        value = receipt()
        value["phases"] = plan["phases"]
        self.write(self.path, value)
        self.assert_rejected()

    def test_required_record_data_cannot_be_omitted(self):
        for field in (
            "job_id",
            "state",
            "at_unix_ms",
            "exit_code",
            "log_bytes",
            "output_complete",
        ):
            with self.subTest(field=field):
                value = receipt()
                del value[field]
                self.write(self.path, value)
                self.assert_rejected()

    def test_invalid_scalar_types_ranges_and_protocol_are_rejected(self):
        cases = [
            ("state", "running"),
            ("state", []),
            ("job_id", " "),
            ("launch_nonce", "not-a-nonce"),
            ("exit_code", True),
            ("exit_code", None),
            ("exit_code", 2**31),
            ("exit_code", -(2**31) - 1),
            ("at_unix_ms", True),
            ("at_unix_ms", -1),
            ("at_unix_ms", 2**64),
            ("at_unix_ms", float("nan")),
            ("output_complete", 1),
            ("terminal_publication_protocol", True),
            ("terminal_publication_protocol", 2),
        ]
        for field, invalid in cases:
            with self.subTest(field=field, invalid=invalid):
                value = receipt()
                value[field] = invalid
                self.write(self.path, value)
                self.assert_rejected()

    def test_log_shape_and_types_are_closed(self):
        cases = [
            ("log_bytes", {"seen": 4}),
            ("log_errors", {"message": "plan"}),
            ("log_synced", 1),
            ("log_truncated", "false"),
        ]
        for field, invalid in cases:
            with self.subTest(field=field):
                value = receipt()
                value[field]["stderr"] = invalid
                self.write(self.path, value)
                self.assert_rejected()
        for invalid in (True, -1, 2**64):
            value = receipt()
            value["log_bytes"]["stderr"]["stored"] = invalid
            self.write(self.path, value)
            self.assert_rejected()

    def test_missing_malformed_duplicate_and_unreadable_json_fail_closed(self):
        self.assert_rejected()
        encoded = json.dumps(receipt()).encode()
        for data in (
            b"{",
            b"[]",
            b"null",
            b"\xff",
            encoded[:-1] + b', "state": "failed"}',
            encoded.replace(b'"seen": 4', b'"seen": 4, "seen": 4', 1),
        ):
            with self.subTest(data_prefix=data[:12]):
                self.write(self.path, data)
                self.assert_rejected()
        self.write(self.path, receipt())
        with patch.object(Path, "read_text", side_effect=PermissionError("fixture")):
            self.assert_rejected()

    def test_other_path_rules_and_non_json_names_remain_forbidden(self):
        versioned = next(
            rule
            for rule in self.system["forbiddenLegacyPathRules"]
            if rule["id"] == "versioned-development-plan"
        )
        self.system["forbiddenLegacyPathRules"].remove(versioned)
        self.system["forbiddenLegacyPathRules"].insert(0, versioned)
        snapshot = self.system["knownLegacyDeletion"]["copiedSnapshotPath"]
        for name, rule in [
            (snapshot + "/QUALIFICATION_STATUS.json", "hepta-vnext-tree"),
            ("docs/archive/QUALIFICATION_STATUS.json", "in-tree-archive"),
            ("jobs/QUALIFICATION_STATUS.md", "versioned-development-plan"),
            ("jobs/QUALIFICATION_STATUS.yaml", "versioned-development-plan"),
        ]:
            with self.subTest(path=name):
                self.write(name, receipt())
                self.assert_rejected(name, rule)

    def test_directory_symlink_and_repository_escape_get_no_exception(self):
        target = self.root / self.path
        target.mkdir(parents=True)
        self.assert_rejected()
        target.rmdir()
        with tempfile.TemporaryDirectory() as outside:
            original = Path(outside) / "record.json"
            original.write_text(json.dumps(receipt()))
            try:
                target.symlink_to(original)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation unavailable")
            self.assert_rejected()
            self.assertFalse(native_terminal_receipt(self.root, str(original)))
            self.assertFalse(native_terminal_receipt(self.root, "../" + self.path))

    def test_preserve_policy_is_required(self):
        self.write(self.path, receipt())
        for policy in ({}, {"implementationContractsPreserved": False}):
            self.system["preservePolicy"] = policy
            self.assert_rejected()

    def test_receipt_exception_does_not_suppress_reference_failure(self):
        value = receipt("failed")
        value["log_errors"]["stderr"] = self.system["forbiddenLegacyReferenceRules"][0][
            "regex"
        ]
        self.write(self.path, value)
        self.assertTrue(native_terminal_receipt(self.root, self.path))
        with self.assertRaisesRegex(SystemExit, "dangling legacy references"):
            DOCS.verify_legacy(self.system, [self.path])

    def test_existing_success_and_failure_evidence_are_classified_without_changes(self):
        base = (
            REPOSITORY
            / "research/hcsn_continuation_20261228/editing/results/pocket4_v1"
        )
        for name in ("QUALIFICATION_STATUS.json", "PACKAGING_STATUS.json"):
            original = (base / name).read_bytes()
            self.write(self.path, original)
            self.assert_paths([self.path], [])
            self.assertEqual((base / name).read_bytes(), original)
        failure = (
            REPOSITORY
            / "tools/hcsn/fixed_upper_moving_feature_probe_20261222/SYNTHETIC_IMPORT_FAILURE_V1.json"
        )
        self.write(self.path, json.loads(failure.read_bytes())["status"])
        self.assert_paths([self.path], [])


if __name__ == "__main__":
    unittest.main()
