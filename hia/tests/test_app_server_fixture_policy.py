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
    for binary, name in identities + policy.excluded_ids():
        suite = suites.setdefault(binary, {"binary-id": binary, "package-name": policy.PACKAGE,
                                            "status": "listed", "testcases": {}})
        suite["testcases"][name] = {"kind": "test", "filter-match": {"status": "matches"},
                                     "ignored": [binary, name] in policy.excluded_ids()}
    return {"rust-suites": suites, "test-count": len(identities) + len(policy.excluded_ids())}


class AppFixturePolicy(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.repo = Path(self.directory.name)
        for name in policy.fixture_sources():
            source = self.repo / name
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_bytes((ROOT / name).read_bytes())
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
        for native, new_count in ((False, 31), (True, 34)):
            with self.subTest(native=native):
                result = self.admit(inventory(native), native)
                self.assertEqual(result["compiled_test_count"], 1348 + new_count)
                self.assertEqual(result["selected_test_count"], 1345 + new_count)
                self.assertEqual(result["selected_test_ids"], sorted(old + policy.new_ids(native)))
                self.assertEqual(result["required_parent_ids"], policy.parent_ids())
                self.assertEqual(result["helper_parent_ids"], policy.helper_parent_ids())
                self.assertEqual(result["fixture_sources"], policy.fixture_sources())
                self.assertFalse(result["historical_failure_reclassified"])

    def test_unknown_ignored_missing_worker_and_nonignored_worker_are_rejected(self):
        data = inventory(False)
        bad = copy.deepcopy(data)
        bad["rust-suites"][policy.PACKAGE]["testcases"]["unknown_ignored"] = {
            "kind": "test", "ignored": True, "filter-match": {"status": "matches"}}
        bad["test-count"] += 1
        with self.assertRaisesRegex(ValueError, "unreviewed ignored"):
            self.admit(bad)
        for binary, name in policy.excluded_ids():
            for action in ("delete", "unignore"):
                with self.subTest(binary=binary, name=name, action=action):
                    bad = copy.deepcopy(data)
                    cases = bad["rust-suites"][binary]["testcases"]
                    if action == "delete":
                        del cases[name]
                        bad["test-count"] -= 1
                    else:
                        cases[name]["ignored"] = False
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
        result = policy.admit_result(selection, cases, ["3"], log)
        self.assertEqual(result["executed_test_count"], 1376)
        for bad_cases in (cases[:-1], cases + [cases[0]]):
            with self.assertRaisesRegex(ValueError, "JUnit differs"):
                policy.admit_result(selection, bad_cases, ["3"], log)
        for tag in ("failure", "error", "skipped", "rerunFailure", "flakyFailure"):
            failed = copy.deepcopy(cases)
            ET.SubElement(failed[0], tag)
            with self.assertRaisesRegex(ValueError, "unsuccessful or retried"):
                policy.admit_result(selection, failed, ["3"], log)
        for skipped in ([], ["0"], ["1"], ["2"], ["4"], ["3", "0"]):
            with self.assertRaisesRegex(ValueError, "skip count"):
                policy.admit_result(selection, cases, skipped, log)

    def test_zsh_successful_early_returns_cannot_count_as_qualified(self):
        selection = self.admit(inventory(False))
        cases = [ET.Element("testcase", classname=binary, name=name)
                 for binary, name in selection["selected_test_ids"]]
        marker = "using zsh path for zsh-fork test: /qualified/zsh\n"
        for log in ("", marker * 3, marker * 5, marker * 4 + "skipping zsh fork test"):
            with self.assertRaisesRegex(ValueError, "four real App zsh"):
                policy.admit_result(selection, cases, ["3"], log)

    def test_native_route_and_exact_child_filter_are_in_owner_commands(self):
        self.assertTrue(crash_fixture_policy.has_fixture(policy.PACKAGE))
        command = crash_fixture_policy.inventory_command(policy.PACKAGE, True, Path("config"))
        self.assertIn("--tests", command)
        self.assertEqual(command[command.index("--features") + 1],
                         "codex-app-server/hia-native,codex-hepta-memory/hia-native")
        arguments = policy.command_arguments()
        self.assertEqual(arguments[arguments.index("--test-threads") + 1], "1")
        expression = arguments[arguments.index("-E") + 1]
        for binary, child in policy.excluded_ids():
            self.assertIn("binary_id(=" + binary + ") & test(=" + child + ")", expression)
        for _, parent in policy.parent_ids():
            self.assertNotIn(parent, expression)


    def test_uds_child_is_bound_only_to_the_real_release_parent(self):
        selection = self.admit(inventory(False))
        original = [[[policy.BINARY, child], [policy.BINARY, policy.PARENT]]
                    for child in policy.WORKERS]
        child = [policy.PACKAGE, policy.DRAIN_CHILD]
        parent = [policy.PACKAGE, policy.DRAIN_PARENT]
        self.assertEqual(selection["helper_parent_ids"], sorted(original + [[child, parent]]))
        self.assertNotIn(child, selection["selected_test_ids"])
        self.assertIn(parent, selection["selected_test_ids"])
        cases = [ET.Element("testcase", classname=binary, name=name)
                 for binary, name in selection["selected_test_ids"]]
        log = "using zsh path for zsh-fork test: /qualified/zsh\n" * 4
        for field, value in (("helper_parent_ids", original),
                             ("helper_parent_ids", sorted(original + [[child, original[0][1]]])),
                             ("required_parent_ids", [original[0][1]]),
                             ("excluded_fixture_ids", [row[0] for row in original]),
                             ("excluded_fixture_count", 2)):
            with self.subTest(field=field, value=value):
                bad = copy.deepcopy(selection)
                bad[field] = value
                with self.assertRaisesRegex(ValueError, "binding differs"):
                    policy.admit_result(bad, cases, ["3"], log)
        with self.assertRaisesRegex(ValueError, "JUnit differs"):
            policy.admit_result(selection, cases + [ET.Element("testcase", classname=child[0],
                                                               name=child[1])], ["3"], log)

    def test_added_failure_controls_are_exact_and_not_a_substitute_for_original_tests(self):
        expected = {
            "thread_state::listener_task_tests::listener_owner_drop_releases_tasks_that_hold_the_manager",
            "thread_state::listener_task_tests::timed_out_listener_drain_can_be_aborted_without_reopening_admission",
            "thread_state::listener_task_tests::listener_panic_is_not_a_successful_drain_receipt",
            "drain_handle_tests::embedded_owner::drain_ack_waits_for_prompt_owner_release",
            "effective_plugin_change::tests::completed_plugin_work_reports_successful_shutdown",
            "effective_plugin_change::tests::owner_requested_plugin_cancellation_reports_successful_shutdown",
            "effective_plugin_change::tests::panicked_plugin_work_does_not_report_successful_shutdown",
            "effective_plugin_change::tests::cancelled_entered_config_work_does_not_report_successful_shutdown",
            "thread_state::listener_shutdown_tests::clearing_listeners_keeps_a_prior_panic_as_a_failed_drain",
            "thread_state::listener_shutdown_tests::clearing_live_listeners_acknowledges_joined_owner_requested_cancellation",
            "thread_state::listener_shutdown_tests::clearing_listeners_preserves_an_earlier_forced_abort_failure",
            "otel_reloader::tests::failed_retired_provider_is_not_a_successful_shutdown",
            "thread_state::listener_shutdown_tests::clearing_listeners_reports_closed_drain_to_all_waiters",
            "thread_state::listener_shutdown_tests::clearing_listeners_reports_notification_before_successful_join",
            "in_process::tests::in_process_shutdown_rejects_missing_ack_after_releasing_runtime_owner",
            "in_process::tests::in_process_shutdown_rejects_runtime_panic_after_ack",
            "in_process::tests::in_process_shutdown_timeout_still_disposes_runtime_owner",
        }
        self.assertEqual(set(policy.REVIEWED_SHUTDOWN_TESTS), expected)
        self.assertEqual(len(policy.REVIEWED_SHUTDOWN_TESTS), len(expected))
        self.assertEqual(len(policy.COMMON_LIFECYCLE_TESTS), 10)
        for name in policy.COMMON_LIFECYCLE_TESTS:
            with self.subTest(original=name):
                bad = inventory(False)
                del bad["rust-suites"][policy.PACKAGE]["testcases"][name]
                bad["test-count"] -= 1
                with self.assertRaisesRegex(ValueError, "new App regression is missing"):
                    self.admit(bad)

    def test_both_subprocess_sources_and_selection_bindings_are_required(self):
        original = self.admit(inventory(False))
        cases = [ET.Element("testcase", classname=binary, name=name)
                 for binary, name in original["selected_test_ids"]]
        log = "using zsh path for zsh-fork test: /qualified/zsh\n" * 4
        for name in policy.fixture_sources():
            with self.subTest(source=name):
                path = self.repo / name
                before = path.read_bytes()
                path.write_bytes(before + b"\n// unreviewed subprocess edit\n")
                with self.assertRaisesRegex(ValueError, "source review"):
                    self.admit(inventory(False))
                path.write_bytes(before)
                bad = copy.deepcopy(original)
                del bad["fixture_sources"][name]
                with self.assertRaisesRegex(ValueError, "unbound App fixture"):
                    policy.admit_result(bad, cases, ["3"], log)
                bad = copy.deepcopy(original)
                bad["fixture_sources"][name] = "0" * 64
                with self.assertRaisesRegex(ValueError, "unbound App fixture"):
                    policy.admit_result(bad, cases, ["3"], log)
        old_schema = copy.deepcopy(original)
        old_schema["schema"] = "codex.hia.app-server-fixture-selection.v1"
        with self.assertRaisesRegex(ValueError, "unbound App fixture"):
            policy.admit_result(old_schema, cases, ["3"], log)


if __name__ == "__main__":
    unittest.main()
