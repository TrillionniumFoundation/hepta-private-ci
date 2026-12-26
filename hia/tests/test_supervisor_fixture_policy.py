"""Exercise ordinary Supervisor selection, parent coverage, and rejected evidence."""

import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET

import test_validate as fixture
import crash_fixture_policy as dispatch
import supervisor_fixture_policy as policy


class SupervisorFixtureTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="supervisor-selection-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        source = self.root / policy.SOURCE
        source.parent.mkdir(parents=True)
        shutil.copyfile(Path(__file__).resolve().parents[2] / policy.SOURCE, source)
        self.path = self.root / "inventory.json"
        self.junit = self.root / "junit.xml"
        self.log = self.root / "stderr"
        self.log.write_text("Starting 3 tests across 1 binary (1 test skipped)\n"
                            "Summary: 3 tests run: 3 passed, 1 skipped\n")
        self.data = {
            "test-count": 4, "rust-suites": {
                policy.BINARY: {
                    "binary-id": policy.BINARY, "package-name": policy.PACKAGE,
                    "status": "listed", "testcases": {
                        policy.WORKER: {"kind": "test", "ignored": True,
                                        "filter-match": {"status": "matches"}},
                        **{name: {"kind": "test", "ignored": False,
                                  "filter-match": {"status": "matches"}}
                           for name in (*policy.PARENTS, "ordinary_case")},
                    }},
                policy.PACKAGE + "::sigkill_crash_matrix": {
                    "binary-id": policy.PACKAGE + "::sigkill_crash_matrix",
                    "package-name": policy.PACKAGE, "status": "listed", "testcases": {}},
            }}
        self.save()

    def save(self):
        self.path.write_text(json.dumps(self.data))

    def xml(self, names):
        suite = ET.Element("testsuite", tests=str(len(names)), skipped="0", failures="0", errors="0")
        for name in names:
            ET.SubElement(suite, "testcase", classname=policy.BINARY, name=name)
        ET.ElementTree(suite).write(self.junit)

    def test_all_ordinary_cases_and_both_real_parents_survive_selection(self):
        selection = policy.admit_inventory(self.root, self.path)
        self.xml([*policy.PARENTS, "ordinary_case"])
        actual = fixture.validate.junit_result(self.junit, self.log, selection)
        self.assertEqual((actual["compiled_test_count"], actual["executed_test_count"],
                          actual["excluded_fixture_ids"]),
                         (4, 3, [[policy.BINARY, policy.WORKER]]))
        self.assertEqual(actual["recovery_parent_ids"],
                         sorted([policy.BINARY, parent] for parent in policy.PARENTS))
        self.assertFalse(actual["qualification_feature_requested"])

    def test_changed_fixture_or_missing_parent_or_worker_is_rejected(self):
        original = copy.deepcopy(self.data)
        for missing in (*policy.PARENTS, policy.WORKER):
            with self.subTest(missing=missing):
                self.data = copy.deepcopy(original)
                del self.data["rust-suites"][policy.BINARY]["testcases"][missing]
                self.data["test-count"] -= 1
                self.save()
                with self.assertRaises(ValueError):
                    policy.admit_inventory(self.root, self.path)
        self.data = original
        self.save()
        with (self.root / policy.SOURCE).open("a") as stream:
            stream.write("\n// changed fixture\n")
        with self.assertRaisesRegex(ValueError, "source needs renewed review"):
            policy.admit_inventory(self.root, self.path)

    def test_unreviewed_ignored_filtered_or_wrong_owner_case_is_rejected(self):
        original = copy.deepcopy(self.data)
        for change in ("ignored", "filtered", "owner", "binary", "count", "listed"):
            with self.subTest(change=change):
                self.data = copy.deepcopy(original)
                suite = self.data["rust-suites"][policy.BINARY]
                if change == "ignored":
                    suite["testcases"]["ordinary_case"]["ignored"] = True
                elif change == "filtered":
                    suite["testcases"]["ordinary_case"]["filter-match"] = {
                        "status": "mismatch", "reason": "expression"}
                elif change == "owner":
                    suite["package-name"] = "codex-unrelated"
                elif change == "binary":
                    suite["binary-id"] = policy.PACKAGE
                elif change == "count":
                    self.data["test-count"] += 1
                else:
                    suite["status"] = "skipped"
                self.save()
                with self.assertRaises(ValueError):
                    policy.admit_inventory(self.root, self.path)

    def test_duplicate_missing_and_standalone_child_junit_are_rejected(self):
        selection = policy.admit_inventory(self.root, self.path)
        for names in ([*policy.PARENTS], [*policy.PARENTS, policy.WORKER],
                      [*policy.PARENTS, policy.PARENTS[0]], [*policy.PARENTS, "unlisted"]):
            with self.subTest(names=names):
                self.xml(names)
                with self.assertRaises(ValueError):
                    fixture.validate.junit_result(self.junit, self.log, selection)

    def test_failed_skipped_retried_and_bad_skip_accounting_are_rejected(self):
        selection = policy.admit_inventory(self.root, self.path)
        for tag in ("failure", "error", "skipped", "flakyFailure", "flakyError",
                    "rerunFailure", "rerunError"):
            with self.subTest(tag=tag):
                self.xml([*policy.PARENTS, "ordinary_case"])
                tree = ET.parse(self.junit)
                ET.SubElement(tree.getroot().find("testcase"), tag)
                tree.write(self.junit)
                with self.assertRaises(ValueError):
                    fixture.validate.junit_result(self.junit, self.log, selection)
        self.xml([*policy.PARENTS, "ordinary_case"])
        for text in ("", "Summary: 3 passed, 0 skipped", "Summary: 3 passed, 2 skipped"):
            with self.subTest(text=text):
                self.log.write_text(text)
                with self.assertRaises(ValueError):
                    fixture.validate.junit_result(self.junit, self.log, selection)

    def test_tampered_parent_map_and_selection_binding_are_rejected(self):
        selected = policy.admit_inventory(self.root, self.path)
        self.xml([*policy.PARENTS, "ordinary_case"])
        for field, value in (("helper_parent_ids", []), ("required_parent_ids", []),
                             ("source_sha256", "0" * 64), ("excluded_fixture_ids", []),
                             ("compiled_test_count", 99)):
            with self.subTest(field=field):
                selection = {**selected, field: value}
                with self.assertRaises(ValueError):
                    fixture.validate.junit_result(self.junit, self.log, selection)

    def test_selection_and_execution_share_the_two_native_features_without_qualification(self):
        config = self.root / "nextest.toml"
        for native in (False, True):
            with self.subTest(native=native):
                inventory = dispatch.inventory_command(policy.PACKAGE, native, config)
                command = fixture.validate.owner_command(policy.PACKAGE, native, config)
                self.assertIn("--run-ignored", inventory)
                self.assertIn("--run-ignored", command)
                self.assertEqual(command[command.index("--retries") + 1], "0")
                self.assertEqual(command[command.index("-E") + 1],
                    "not (binary_id(=" + policy.BINARY + ") & test(=" + policy.WORKER + "))")
                if native:
                    expected = "codex-hepta-memory/hia-native,codex-hepta-supervisor/hia-native"
                    self.assertEqual(inventory[inventory.index("--features") + 1], expected)
                    self.assertEqual(command[command.index("--features") + 1], expected)
                else:
                    self.assertNotIn("--features", inventory)
                    self.assertNotIn("--features", command)
                self.assertNotIn("qualification", " ".join(command))


if __name__ == "__main__":
    unittest.main()
