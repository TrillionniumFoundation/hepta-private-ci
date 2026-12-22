"""Policy controls use actual f46 identities plus explicitly synthetic new metadata."""

import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app_server_fixture_policy as policy
import crash_fixture_policy


ROOT = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).with_name("fixtures") / "app_server_f46_selected_ids.json"


def inventory(native):
    identities = json.loads(FIXTURE.read_text()) + policy.new_ids(native)
    suites = {}
    for binary, name in identities + [[policy.BINARY, worker] for worker in policy.WORKERS]:
        suite = suites.setdefault(binary, {"binary-id": binary, "package-name": policy.PACKAGE,
                                            "status": "listed", "testcases": {}})
        suite["testcases"][name] = {"kind": "test", "filter-match": {"status": "matches"},
                                     "ignored": binary == policy.BINARY and name in policy.WORKERS}
    return {"rust-suites": suites, "test-count": len(identities) + 2}


class AppFixturePolicy(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.repo = Path(self.directory.name)
        source = self.repo / policy.SOURCE
        source.parent.mkdir(parents=True)
        source.write_bytes((ROOT / policy.SOURCE).read_bytes())
        self.path = self.repo / "inventory.json"

    def admit(self, data, native=False):
        self.path.write_text(json.dumps(data))
        return policy.admit_inventory(self.repo, self.path, native)

    def test_original_f46_identity_fixture_is_exact(self):
        self.assertEqual(hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
                         "af466c1904447233606127775cd0610c28d4e332841f5a90a536d0b12b503e9c")
        old = json.loads(FIXTURE.read_text())
        self.assertEqual(len(old), 1345)
        self.assertEqual(policy.identities_sha256(old), policy.BASELINE_IDS_SHA256)

    def test_both_modes_keep_every_old_identity_and_only_the_reviewed_additions(self):
        old = json.loads(FIXTURE.read_text())
        for native, new_count in ((False, 14), (True, 17)):
            with self.subTest(native=native):
                result = self.admit(inventory(native), native)
                self.assertEqual(result["compiled_test_count"], 1347 + new_count)
                self.assertEqual(result["selected_test_count"], 1345 + new_count)
                self.assertEqual(result["selected_test_ids"], sorted(old + policy.new_ids(native)))
                self.assertEqual(result["required_parent_ids"], [[policy.BINARY, policy.PARENT]])
                self.assertFalse(result["historical_failure_reclassified"])

    def test_unknown_ignored_missing_worker_and_nonignored_worker_are_rejected(self):
        data = inventory(False)
        bad = copy.deepcopy(data)
        bad["rust-suites"][policy.PACKAGE]["testcases"]["unknown_ignored"] = {
            "kind": "test", "ignored": True, "filter-match": {"status": "matches"}}
        bad["test-count"] += 1
        with self.assertRaisesRegex(ValueError, "unreviewed ignored"):
            self.admit(bad)
        for action in ("delete", "unignore"):
            bad = copy.deepcopy(data)
            cases = bad["rust-suites"][policy.BINARY]["testcases"]
            if action == "delete":
                del cases[policy.WORKERS[0]]
                bad["test-count"] -= 1
            else:
                cases[policy.WORKERS[0]]["ignored"] = False
            with self.assertRaises(ValueError):
                self.admit(bad)

    def test_missing_old_test_parent_or_new_regression_is_rejected(self):
        old = json.loads(FIXTURE.read_text())
        for key in [old[0], [policy.BINARY, policy.PARENT]] + policy.new_ids(False):
            with self.subTest(identity=key):
                data = inventory(False)
                del data["rust-suites"][key[0]]["testcases"][key[1]]
                data["test-count"] -= 1
                with self.assertRaises(ValueError):
                    self.admit(data)

    def test_unreviewed_lifecycle_identity_is_rejected(self):
        data = inventory(False)
        data["rust-suites"][policy.PACKAGE]["testcases"][
            "otel_reloader::tests::unreviewed_shutdown_behavior"
        ] = {"kind": "test", "ignored": False, "filter-match": {"status": "matches"}}
        data["test-count"] += 1
        with self.assertRaisesRegex(ValueError, "identities differ"):
            self.admit(data)

    def test_filtered_test_count_and_source_drift_are_rejected(self):
        data = inventory(False)
        key = json.loads(FIXTURE.read_text())[0]
        data["rust-suites"][key[0]]["testcases"][key[1]]["filter-match"] = {
            "status": "mismatch", "reason": "expression"}
        with self.assertRaisesRegex(ValueError, "filtered"):
            self.admit(data)
        data = inventory(False)
        data["test-count"] -= 1
        with self.assertRaisesRegex(ValueError, "count differs"):
            self.admit(data)
        (self.repo / policy.SOURCE).write_text("modified fixture\n")
        with self.assertRaisesRegex(ValueError, "source review"):
            self.admit(inventory(False))

    def test_junit_identity_failures_retries_and_worker_skip_count_are_checked(self):
        selection = self.admit(inventory(False))
        cases = [ET.Element("testcase", classname=binary, name=name)
                 for binary, name in selection["selected_test_ids"]]
        log = ("using zsh path for zsh-fork test: /qualified/zsh\n" * 4)
        result = policy.admit_result(selection, cases, ["2"], log)
        self.assertEqual(result["executed_test_count"], 1359)
        for bad_cases in (cases[:-1], cases + [cases[0]]):
            with self.assertRaisesRegex(ValueError, "JUnit differs"):
                policy.admit_result(selection, bad_cases, ["2"], log)
        for tag in ("failure", "error", "skipped", "rerunFailure", "flakyFailure"):
            failed = copy.deepcopy(cases)
            ET.SubElement(failed[0], tag)
            with self.assertRaisesRegex(ValueError, "unsuccessful or retried"):
                policy.admit_result(selection, failed, ["2"], log)
        for skipped in ([], ["0"], ["1"], ["3"], ["2", "0"]):
            with self.assertRaisesRegex(ValueError, "skip count"):
                policy.admit_result(selection, cases, skipped, log)

    def test_zsh_successful_early_returns_cannot_count_as_qualified(self):
        selection = self.admit(inventory(False))
        cases = [ET.Element("testcase", classname=binary, name=name)
                 for binary, name in selection["selected_test_ids"]]
        marker = "using zsh path for zsh-fork test: /qualified/zsh\n"
        for log in ("", marker * 3, marker * 5, marker * 4 + "skipping zsh fork test"):
            with self.assertRaisesRegex(ValueError, "four real App zsh"):
                policy.admit_result(selection, cases, ["2"], log)

    def test_native_route_and_exact_child_filter_are_in_owner_commands(self):
        self.assertTrue(crash_fixture_policy.has_fixture(policy.PACKAGE))
        command = crash_fixture_policy.inventory_command(policy.PACKAGE, True, Path("config"))
        self.assertIn("--tests", command)
        self.assertEqual(command[command.index("--features") + 1],
                         "codex-app-server/hia-native,codex-hepta-memory/hia-native")
        arguments = policy.command_arguments()
        self.assertEqual(arguments[arguments.index("--test-threads") + 1], "1")
        expression = arguments[arguments.index("-E") + 1]
        for child in policy.WORKERS:
            self.assertIn("binary_id(=" + policy.BINARY + ") & test(=" + child + ")", expression)
        self.assertNotIn(policy.PARENT, expression)


if __name__ == "__main__":
    unittest.main()
