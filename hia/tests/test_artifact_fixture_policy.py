#!/usr/bin/env python3
"""Negative admission tests; synthetic records here are not runtime evidence."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hia"))
import artifact_fixture_policy as policy
import qualification_artifacts_policy as original_policy
import crash_fixture_policy as fixtures
import validate

class ArtifactFixturePolicyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        for name in policy.SOURCE_SHA256:
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, path)
        self.binary = self.root / "compiled-inventory-fixture"
        self.binary.write_bytes(b"synthetic inventory input; never executed")
        self.binary.chmod(0o700)
        self.inventory = self.root / "inventory.json"
        cases = {name: {"kind": "test", "ignored": False, "filter-match": {"status": "matches"}}
                 for name in (*policy.PARENTS, *policy.ORDINARY_WORKERS, "ordinary_case")}
        cases.update({name: {"kind": "test", "ignored": True,
                             "filter-match": {"status": "mismatch", "reason": "ignored"}}
                      for name in policy.DELEGATED_WORKERS})
        self.data = {"test-count": len(cases), "rust-suites": {policy.BINARY: {
            "binary-id": policy.BINARY, "package-name": policy.PACKAGE,
            "binary-path": str(self.binary), "status": "listed", "testcases": cases}}}
        self.write_inventory()
        self.prefix = self.root / "reports" / "native-artifact"
        policy.owner_environment({}, self.prefix)
        self.selection = policy.admit_inventory(self.repo, self.inventory, self.prefix)
        sha = self.selection["binaries"][policy.BINARY]["sha256"]
        stdout = b"child completed: COLD_OWNER_ACK_RECHECKED\n"
        self.reports = {
            "owner-host": {"schema": policy.REPORT_SCHEMA, "name": "owner-host", "binary_sha256": sha,
                           "stages": [{"stage": stage, "child_pid": index + 10,
                                       "exit_success": False, "signal": 9,
                                       "marker_sha256": hashlib.sha256(stage.encode()).hexdigest(),
                                       "recovered_phase": phase}
                                      for index, (stage, phase) in enumerate(policy.STAGES)]},
            "sharded-cold": {"schema": policy.REPORT_SCHEMA, "name": "sharded-cold", "binary_sha256": sha,
                             "child_pid": 99, "exit_success": True, "exit_code": 0, "marker_seen": True,
                             "stdout_sha256": hashlib.sha256(stdout).hexdigest(), "stdout_hex": stdout.hex()},
        }
        self.write_reports()
        self.cases = [ET.Element("testcase", {"classname": binary, "name": name})
                      for binary, name in self.selection["selected_test_ids"]]

    def write_inventory(self):
        self.inventory.write_text(json.dumps(self.data))

    def write_reports(self):
        for name, path in policy.report_paths(self.prefix).items():
            path.write_text(json.dumps(self.reports[name]))

    def admit(self):
        return policy.admit_result(self.selection, self.cases, ["1"])

    def test_exact_ordinary_selection_and_nine_child_observations(self):
        result = self.admit()
        self.assertEqual(result["ordinary_skipped_tests"], 0)
        self.assertEqual(result["actual_child_processes"], 9)
        self.assertEqual(result["sigkill_recoveries"], 8)
        self.assertEqual(result["excluded_fixture_count"], 1)

    def test_new_ignored_or_filtered_case_is_rejected(self):
        original = copy.deepcopy(self.data)
        for case in ({"kind": "test", "ignored": True, "filter-match": {"status": "mismatch", "reason": "ignored"}},
                     {"kind": "test", "ignored": False, "filter-match": {"status": "mismatch", "reason": "expression"}}):
            self.data = copy.deepcopy(original)
            self.data["rust-suites"][policy.BINARY]["testcases"]["ordinary_case"] = case
            self.write_inventory()
            with self.assertRaises(ValueError):
                policy.admit_inventory(self.repo, self.inventory, self.prefix)

    def test_missing_parent_worker_or_unignored_worker_is_rejected(self):
        original = copy.deepcopy(self.data)
        for name in (*policy.PARENTS, *policy.WORKERS):
            self.data = copy.deepcopy(original)
            del self.data["rust-suites"][policy.BINARY]["testcases"][name]
            self.data["test-count"] -= 1
            self.write_inventory()
            with self.assertRaises(ValueError):
                policy.admit_inventory(self.repo, self.inventory, self.prefix)
        self.data = original
        self.data["rust-suites"][policy.BINARY]["testcases"][policy.WORKERS[0]] = {
            "kind": "test", "ignored": False, "filter-match": {"status": "matches"}}
        self.write_inventory()
        with self.assertRaises(ValueError):
            policy.admit_inventory(self.repo, self.inventory, self.prefix)

    def test_actual_parent_results_and_precise_exclusions_are_required(self):
        with self.assertRaises(ValueError):
            policy.admit_result(self.selection, self.cases[:-1], ["1"])
        with self.assertRaises(ValueError):
            policy.admit_result(self.selection, self.cases + self.cases[:1], ["1"])
        for skips in ([], ["0"], ["2"], ["3"], ["1", "2"]):
            with self.assertRaises(ValueError):
                policy.admit_result(self.selection, self.cases, skips)

    def test_missing_drifted_or_incomplete_owner_child_proof_fails(self):
        original = copy.deepcopy(self.reports)
        for field, value in (("signal", 15), ("recovered_phase", 4),
                             ("exit_success", True), ("marker_sha256", "0" * 64)):
            self.reports = copy.deepcopy(original)
            self.reports["owner-host"]["stages"][0][field] = value
            self.write_reports()
            with self.assertRaises(ValueError):
                self.admit()
        self.reports = copy.deepcopy(original)
        self.reports["owner-host"]["stages"].pop()
        self.write_reports()
        with self.assertRaises(ValueError):
            self.admit()
        policy.report_paths(self.prefix)["owner-host"].unlink()
        with self.assertRaises(FileNotFoundError):
            self.admit()

    def test_cold_exit_output_marker_and_actual_binary_binding_are_required(self):
        original = copy.deepcopy(self.reports)
        for field, value in (("exit_success", False), ("exit_code", 1), ("marker_seen", False),
                             ("stdout_sha256", "0" * 64), ("binary_sha256", "0" * 64)):
            self.reports = copy.deepcopy(original)
            self.reports["sharded-cold"][field] = value
            self.write_reports()
            with self.assertRaises(ValueError):
                self.admit()
        self.reports = copy.deepcopy(original)
        self.reports["sharded-cold"]["stdout_hex"] = b"no completion".hex()
        self.reports["sharded-cold"]["stdout_sha256"] = hashlib.sha256(b"no completion").hexdigest()
        self.write_reports()
        with self.assertRaises(ValueError):
            self.admit()

    def test_transported_selection_uses_receipts_but_live_inventory_requires_binary(self):
        self.binary.unlink()
        replay = policy.replay_inventory(self.repo, self.inventory, self.selection, self.prefix)
        self.assertEqual(policy.admit_result(replay, self.cases, ["1"])["actual_child_processes"], 9)
        with self.assertRaises(FileNotFoundError):
            policy.admit_inventory(self.repo, self.inventory, self.prefix)
        self.inventory.write_text(self.inventory.read_text() + "\n")
        with self.assertRaises(ValueError):
            policy.replay_inventory(self.repo, self.inventory, self.selection, self.prefix)

    def test_source_changes_require_review_and_fixture_environment_is_fresh(self):
        path = self.repo / next(iter(policy.SOURCE_SHA256))
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaises(ValueError):
            policy.admit_inventory(self.repo, self.inventory, self.prefix)
        inherited = {key: "untrusted" for key in policy.FIXTURE_ENV}
        inherited["PRESERVED"] = "yes"
        fresh = self.root / "reports" / "fresh"
        env = policy.owner_environment(inherited, fresh)
        self.assertEqual(env, {policy.PREFIX_ENV: str(fresh), "PRESERVED": "yes"})
        with self.assertRaises(ValueError):
            policy.owner_environment({}, self.prefix)

    def test_standard_owner_routes_keep_helpers_under_their_parents(self):
        self.assertTrue(fixtures.has_fixture(policy.PACKAGE))
        command = validate.owner_command(policy.PACKAGE, False, self.root / "nextest.toml")
        self.assertNotIn("--run-ignored", command)
        self.assertIn("--ignore-default-filter", command)
        self.assertEqual(fixtures.admit_result(self.selection, self.cases, ["1"])["actual_child_processes"], 9)

    def test_matrix_rechecks_transported_children_and_their_recorded_hashes(self):
        import validation_matrix as matrix
        name = "native-" + policy.PACKAGE
        (self.root / "logs").mkdir()
        inventory = self.root / "logs" / (name + "-selection.stdout")
        shutil.copyfile(self.inventory, inventory)
        log = self.root / "logs" / (name + ".stderr")
        log.write_text("4 tests run: 4 passed, 1 skipped\n")
        xml = self.root / "reports" / (name + ".xml")
        suite = ET.Element("testsuite", {"tests": str(len(self.cases)), "failures": "0",
                                        "errors": "0", "skipped": "0"})
        for case in self.cases:
            suite.append(copy.deepcopy(case))
        ET.ElementTree(suite).write(xml)
        recorded = validate.junit_result(xml, log, self.selection)
        summary = {"plan": {"consumer_modes": ["native"], "reports": {},
                            "junit": {name: {"package": policy.PACKAGE, "mode": "native"}}},
                   "stages": [{"name": name, "result": recorded},
                              {"name": name + "-selection", "result": self.selection}]}
        self.binary.unlink()
        matrix.check_evidence(self.repo, self.root, summary)
        # This remains a semantically valid child observation, but its bytes
        # differ from the runtime-admitted report and must not survive transport.
        self.reports["owner-host"]["stages"][0]["child_pid"] += 100
        self.write_reports()
        with self.assertRaises(ValueError):
            matrix.check_evidence(self.repo, self.root, summary)

    def test_matrix_plan_includes_full_owner_and_compiled_selection(self):
        import validation_matrix as matrix
        data = {"lock": {"modules": []}, "owners": [{"package": policy.PACKAGE}],
                "platform_components": [], "domain_abi_modules": []}
        for mode in matrix.MODES:
            plan = matrix.plan(data, mode, True)
            name = mode + "-" + policy.PACKAGE
            self.assertIn(name + "-selection", plan["stages"])
            self.assertEqual(plan["junit"][name], {"package": policy.PACKAGE, "mode": mode})


    def full_inventory(self):
        data = copy.deepcopy(self.data)
        for suite in data["rust-suites"].values():
            for case in suite["testcases"].values():
                case["filter-match"] = {"status": "matches"}
        return data

    def test_original_custody_and_recorder_select_the_same_complete_inventory(self):
        data = self.full_inventory()
        selected = original_policy.admit_inventory(data)
        self.assertEqual(selected["selected_test_ids"], self.selection["selected_test_ids"])
        self.assertEqual(selected["delegated_child_ids"], self.selection["excluded_fixture_ids"])
        self.assertEqual(selected["compiled_test_count"], self.selection["compiled_test_count"])
        self.assertIn([policy.BINARY, policy.WORKERS[1]], selected["selected_test_ids"])
        self.assertEqual(selected["child_parent_ids"], [
            {"child": [policy.BINARY, child], "parent": [policy.BINARY, parent],
             "source_path": original_policy.SOURCE_PATHS[child],
             "standalone_child_qualified": False}
            for child, parent in sorted(zip(policy.WORKERS, policy.PARENTS))
        ])
        arguments = original_policy.command_arguments(selected)
        expression = arguments[arguments.index("-E") + 1]
        self.assertIn(policy.WORKERS[0], expression)
        self.assertNotIn(policy.WORKERS[1], expression)
        result = original_policy.admit_execution(
            data, selected, self.cases, "4 tests run: 4 passed, 1 skipped\n")
        self.assertEqual(result["delegated_child_count"], 1)
        self.assertEqual(len(result["original_parent_protocols"]), 2)
        self.assertTrue(all(row["original_parent_success_observed"]
                            and row["worker_executed_by_original_parent_protocol"]
                            for row in result["original_parent_protocols"]))
        self.assertFalse(result["whole_product_qualified"])

    def test_ordinary_cold_worker_cannot_be_missing_ignored_or_filtered(self):
        current = copy.deepcopy(self.data)
        full = self.full_inventory()
        worker = policy.WORKERS[1]
        for mode in ("missing", "ignored", "filtered"):
            self.data = copy.deepcopy(current)
            retained = copy.deepcopy(full)
            for data, unfiltered in ((self.data, False), (retained, True)):
                cases = data["rust-suites"][policy.BINARY]["testcases"]
                if mode == "missing":
                    del cases[worker]
                    data["test-count"] -= 1
                elif mode == "ignored":
                    cases[worker]["ignored"] = True
                    cases[worker]["filter-match"] = (
                        {"status": "matches"} if unfiltered else
                        {"status": "mismatch", "reason": "ignored"})
                else:
                    cases[worker]["filter-match"] = {"status": "mismatch", "reason": "expression"}
            self.write_inventory()
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                policy.admit_inventory(self.repo, self.inventory, self.prefix)
            with self.subTest(mode=mode, route="original"), self.assertRaises(ValueError):
                original_policy.admit_inventory(retained)

    def test_original_custody_requires_cold_junit_and_rejects_old_two_skips(self):
        data = self.full_inventory()
        selected = original_policy.admit_inventory(data)
        cold = next(case for case in self.cases if case.get("name") == policy.WORKERS[1])
        without_cold = [case for case in self.cases if case is not cold]
        with self.assertRaises(ValueError):
            original_policy.admit_execution(
                data, selected, without_cold, "3 tests run: 3 passed, 1 skipped\n")
        with self.assertRaises(ValueError):
            original_policy.admit_execution(
                data, selected, self.cases, "4 tests run: 4 passed, 2 skipped\n")
        bad_selection = copy.deepcopy(self.selection)
        bad_selection["selected_test_ids"].remove([policy.BINARY, policy.WORKERS[1]])
        bad_selection["selected_test_count"] -= 1
        bad_selection["compiled_test_count"] -= 1
        with self.assertRaises(ValueError):
            policy.admit_result(bad_selection, without_cold, ["1"])

if __name__ == "__main__":
    unittest.main()
