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
                 for name in (*policy.PARENTS, "ordinary_case")}
        cases.update({name: {"kind": "test", "ignored": True,
                             "filter-match": {"status": "mismatch", "reason": "ignored"}}
                      for name in policy.WORKERS})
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
        return policy.admit_result(self.selection, self.cases, ["2"])

    def test_exact_ordinary_selection_and_nine_child_observations(self):
        result = self.admit()
        self.assertEqual(result["ordinary_skipped_tests"], 0)
        self.assertEqual(result["actual_child_processes"], 9)
        self.assertEqual(result["sigkill_recoveries"], 8)
        self.assertEqual(result["excluded_fixture_count"], 2)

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
            policy.admit_result(self.selection, self.cases[:-1], ["2"])
        with self.assertRaises(ValueError):
            policy.admit_result(self.selection, self.cases + self.cases[:1], ["2"])
        for skips in ([], ["0"], ["1"], ["3"], ["2", "1"]):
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
        self.assertEqual(policy.admit_result(replay, self.cases, ["2"])["actual_child_processes"], 9)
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
        self.assertEqual(fixtures.admit_result(self.selection, self.cases, ["2"])["actual_child_processes"], 9)

    def test_matrix_rechecks_transported_children_and_their_recorded_hashes(self):
        import validation_matrix as matrix
        name = "native-" + policy.PACKAGE
        (self.root / "logs").mkdir()
        inventory = self.root / "logs" / (name + "-selection.stdout")
        shutil.copyfile(self.inventory, inventory)
        log = self.root / "logs" / (name + ".stderr")
        log.write_text("3 tests run: 3 passed, 2 skipped\n")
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
        data = {"owners": [{"package": policy.PACKAGE}],
                "platform_components": [], "domain_abi_modules": []}
        for mode in matrix.MODES:
            plan = matrix.plan(data, mode, True)
            name = mode + "-" + policy.PACKAGE
            self.assertIn(name + "-selection", plan["stages"])
            self.assertEqual(plan["junit"][name], {"package": policy.PACKAGE, "mode": mode})

if __name__ == "__main__":
    unittest.main()
