"""Reject hidden tests while admitting the one reviewed child-process fixture."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import test_validate as fixture
import crash_fixture_policy as policy


class CrashFixtureSelectionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="hia-crash-selection-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        source = self.root / policy.SOURCE
        source.parent.mkdir(parents=True)
        source.write_text("immutable recovery source fixture\n")
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        binding = patch.object(policy, "SOURCE_SHA256", digest)
        binding.start(); self.addCleanup(binding.stop)
        self.path = self.root / "inventory.json"
        self.data = {
            "test-count": 3,
            "rust-suites": {policy.BINARY: {
                "binary-id": policy.BINARY, "package-name": policy.PACKAGE, "status": "listed",
                "testcases": {
                    policy.WORKER: {"kind": "test", "ignored": True,
                                    "filter-match": {"status": "mismatch", "reason": "ignored"}},
                    **{parent: {"kind": "test", "ignored": False,
                                "filter-match": {"status": "matches"}} for parent in policy.PARENTS},
                },
            }},
        }
        self.save()
        self.junit = self.root / "junit.xml"
        self.log = self.root / "stderr"
        self.log.write_text("Starting 2 tests across 1 binary (1 test skipped)\n"
                            "Summary: 2 tests run: 2 passed, 1 skipped\n")

    def save(self):
        self.path.write_text(json.dumps(self.data))

    def xml(self, names):
        suite = ET.Element("testsuite", tests=str(len(names)), skipped="0", failures="0", errors="0")
        for name in names:
            ET.SubElement(suite, "testcase", classname=policy.BINARY, name=name)
        ET.ElementTree(suite).write(self.junit)

    def test_only_parents_are_counted_as_executed_tests(self):
        selection = policy.admit_inventory(self.root, self.path)
        self.xml(policy.PARENTS)
        result = fixture.validate.junit_result(self.junit, self.log, selection)
        self.assertEqual((result["tests"], result["compiled_test_count"],
                          result["excluded_fixture_count"]), (2, 3, 1))
        self.assertEqual(result["excluded_fixture_ids"], [[policy.BINARY, policy.WORKER]])

    def test_modified_fixture_source_requires_review(self):
        (self.root / policy.SOURCE).write_text("different crash source\n")
        with self.assertRaisesRegex(ValueError, "source needs renewed review"):
            policy.admit_inventory(self.root, self.path)

    def test_unreviewed_ignored_or_filtered_tests_are_rejected(self):
        cases = self.data["rust-suites"][policy.BINARY]["testcases"]
        for ignored, match in ((True, {"status": "mismatch", "reason": "ignored"}),
                               (False, {"status": "mismatch", "reason": "expression"})):
            cases["unexpected"] = {"kind": "test", "ignored": ignored, "filter-match": match}
            self.data["test-count"] = 4; self.save()
            with self.assertRaisesRegex(ValueError, "unreviewed ignored or filtered"):
                policy.admit_inventory(self.root, self.path)

    def test_fixture_and_both_parent_identities_are_mandatory(self):
        original = copy.deepcopy(self.data)
        for missing in (policy.WORKER, *policy.PARENTS):
            self.data = copy.deepcopy(original)
            del self.data["rust-suites"][policy.BINARY]["testcases"][missing]
            self.data["test-count"] = 2; self.save()
            with self.assertRaises(ValueError):
                policy.admit_inventory(self.root, self.path)
        self.data = copy.deepcopy(original)
        self.data["rust-suites"][policy.BINARY]["testcases"][policy.WORKER] = {
            "kind": "test", "ignored": False, "filter-match": {"status": "matches"}}
        self.save()
        with self.assertRaisesRegex(ValueError, "explicitly ignored child fixture"):
            policy.admit_inventory(self.root, self.path)

    def test_inventory_count_and_owner_cannot_be_substituted(self):
        original = copy.deepcopy(self.data)
        for change in ("count", "owner", "binary", "status"):
            self.data = copy.deepcopy(original)
            suite = self.data["rust-suites"][policy.BINARY]
            if change == "count":
                self.data["test-count"] = 4
            elif change == "owner":
                suite["package-name"] = "codex-unrelated"
            elif change == "binary":
                suite["binary-id"] = "codex-unrelated"
            else:
                suite["status"] = "skipped"
            self.save()
            with self.assertRaises(ValueError):
                policy.admit_inventory(self.root, self.path)

    def test_junit_must_contain_exactly_the_selected_real_cases(self):
        selection = policy.admit_inventory(self.root, self.path)
        for names in ([policy.PARENTS[0]], [*policy.PARENTS, policy.WORKER],
                      [policy.PARENTS[0], policy.PARENTS[0]], [*policy.PARENTS, "unlisted"]):
            self.xml(names)
            with self.assertRaises(ValueError):
                fixture.validate.junit_result(self.junit, self.log, selection)
        self.xml(policy.PARENTS)
        for count in (0, 2, 9):
            self.log.write_text(f"Summary: 2 tests run, 2 passed, {count} skipped\n")
            with self.assertRaises(ValueError):
                fixture.validate.junit_result(self.junit, self.log, selection)

    def test_other_owners_keep_all_tests_and_reject_any_skip(self):
        command = fixture.validate.owner_command("codex-other", False, self.root / "config")
        self.assertIn("--run-ignored", command)
        fixture_command = fixture.validate.owner_command(policy.PACKAGE, True, self.root / "config")
        self.assertNotIn("--run-ignored", fixture_command)
        self.assertEqual(fixture_command[-2:], ["--features", policy.PACKAGE + "/hia-native"])
        self.xml(policy.PARENTS)
        with self.assertRaisesRegex(ValueError, "reported skipped tests"):
            fixture.validate.junit_result(self.junit, self.log)


if __name__ == "__main__":
    unittest.main()
