#!/usr/bin/env python3
"""Replay parent admission; these fixtures do not execute product tests."""
import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "hia"))
import qualification_evidence_policy as evidence
import qualification_eval_policy as evaluation
import consumer_qualification as qualification
import qualification_algorithm_inputs as algorithm


def fixture(policy):
    ids = (list(policy.ORIGINAL_REQUIRED_IDS) if policy is evidence else
           [*policy.ORIGINAL_COMPILED_IDS, *policy.REQUIRED_SUCCESSOR_IDS])
    ids.append((policy.PACKAGE, "qualification_fixture::additional_current_case"))
    children = ({(policy.PACKAGE, policy.CHILD)} if policy is evidence else set(policy.CHILDREN))
    suites = {}
    for binary, name in sorted(ids):
        suite = suites.setdefault(binary, {
            "binary-id": binary, "package-name": policy.PACKAGE, "status": "listed",
            "kind": "lib" if binary == policy.PACKAGE else "test", "build-platform": "target",
            "testcases": {},
        })
        suite["testcases"][name] = {"kind": "test", "ignored": (binary, name) in children,
                                     "filter-match": {"status": "matches"}}
    data = {"test-count": len(ids), "rust-suites": suites}
    selection = policy.admit_inventory(data)
    cases = [ET.Element("testcase", classname=b, name=n, time="0.001")
             for b, n in selection["selected_test_ids"]]
    log = f"Summary [1.000s] {len(cases)} tests run: {len(cases)} passed, {len(children)} skipped\n"
    return data, selection, cases, log


class DelegatedPolicyTests(unittest.TestCase):
    def test_optional_slow_summary_preserves_complete_admission(self):
        for policy in (evidence, evaluation):
            data, selection, cases, log = fixture(policy)
            before = policy.admit_execution(data, selection, cases, log, REPO)
            for slow in (0, 1, len(cases)):
                colored = "\x1b[32m" + log.replace(" passed,", f" passed ({slow} slow),") + "\x1b[0m"
                with self.subTest(policy=policy.PACKAGE, slow=slow):
                    self.assertEqual(policy.admit_execution(data, selection, cases, colored, REPO), before)
            self.assertFalse(before["whole_product_qualified"])
            self.assertEqual(before["delegated_child_count"], 1 if policy is evidence else 2)

    def test_wrong_counts_retries_and_duplicate_summary_are_rejected(self):
        for policy in (evidence, evaluation):
            data, selected, cases, log = fixture(policy)
            bad_logs = [log + log, log.replace(f"{len(cases)} passed", "0 passed"),
                        log.replace(" skipped", "0 skipped"), "1 binary skipped\n" + log,
                        log.replace(" passed,", " passed (1 slower),")]
            bad_logs += [token + "\n" + log for token in ("RETRY", "FLAKY", "TIMEOUT", "LEAK", "FAIL", "ABORT")]
            for bad in bad_logs:
                with self.subTest(policy=policy.PACKAGE, log=bad), self.assertRaises(ValueError):
                    policy.admit_execution(data, selected, cases, bad, REPO)

    def test_complete_junit_and_no_retry_are_required(self):
        for policy in (evidence, evaluation):
            data, selected, cases, log = fixture(policy)
            bad_cases = [cases[:-1], [*cases, cases[0]], [cases[0], *cases[:-1]]]
            for tag in ("failure", "error", "skipped", "flakyFailure", "rerunFailure", "retry"):
                bad = copy.deepcopy(cases)
                ET.SubElement(bad[0], tag)
                bad_cases.append(bad)
            for bad in bad_cases:
                with self.subTest(policy=policy.PACKAGE), self.assertRaises(ValueError):
                    policy.admit_execution(data, selected, bad, log, REPO)

    def test_only_original_children_can_be_delegated(self):
        for policy in (evidence, evaluation):
            data, _, _, _ = fixture(policy)
            data["rust-suites"][policy.PACKAGE]["testcases"]["qualification_fixture::additional_current_case"]["ignored"] = True
            with self.subTest(policy=policy.PACKAGE), self.assertRaises(ValueError):
                policy.admit_inventory(data)

    def test_original_and_successor_ids_and_unfiltered_inventory_are_required(self):
        for policy in (evidence, evaluation):
            data, _, _, _ = fixture(policy)
            binary, name = ((policy.PACKAGE, policy.PARENT) if policy is evidence else policy.REQUIRED_SUCCESSOR_IDS[0])
            bad = copy.deepcopy(data)
            del bad["rust-suites"][binary]["testcases"][name]
            bad["test-count"] -= 1
            with self.subTest(policy=policy.PACKAGE), self.assertRaises(ValueError):
                policy.admit_inventory(bad)
            data["rust-suites"][binary]["testcases"][name]["filter-match"] = {"status": "mismatch", "reason": "expression"}
            with self.subTest(policy=policy.PACKAGE), self.assertRaises(ValueError):
                policy.admit_inventory(data)


class AlgorithmInputAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.repo = Path(self.temporary.name)
        original = qualification.capsule(REPO, "p3")
        extension = json.loads((REPO / algorithm.PROFILE).read_bytes())
        contract = json.loads((REPO / algorithm.CONTRACT).read_bytes())
        paths = {"hia/toolchain.json", algorithm.PROFILE,
                 "hia/tests/fixtures/qualification_p3_original_ids.json"}
        paths.update(row["path"] for row in original["unchanged_algorithm_input_bindings"])
        paths.update(row["original_fixture"] for row in extension["bindings"])
        paths.update(row["path"] for row in contract["qualification_sources"])
        for relative in paths:
            destination = self.repo / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / relative, destination)

    def test_original_algorithm_and_reviewed_source_extensions_are_admitted_together(self):
        admitted = qualification.admit_algorithm_inputs(self.repo)
        self.assertEqual(admitted["original_algorithm_inputs_verified"], 8)
        self.assertFalse(admitted["historical_pass_transferred"])
        self.assertEqual(set(admitted["current_qualification_source_extensions"]),
                         {algorithm.CONTRACT, algorithm.DRIVER})
        self.assertTrue(all(row["original_semantics_unchanged"] for row in
                            admitted["current_qualification_source_extensions"].values()))

    def test_mutated_original_extension_or_live_consumer_cannot_reuse_admission(self):
        paths = (
            "hia/tests/fixtures/qualification_p3_original_ids.json",
            algorithm.PROFILE,
            "hia/tests/fixtures/qualification_timestamp_original/buffer_contract.json",
            "hia/tests/fixtures/qualification_timestamp_original/test_objective_timestamp_abi.py.txt",
            algorithm.CONTRACT, algorithm.DRIVER,
            "hia/objective_timestamp.hepta",
            "hia/tests/objective_timestamp_oracle.py",
            "codex-rs/hepta-agentd/src/objective_runtime.rs",
        )
        for relative in paths:
            path = self.repo / relative
            original = path.read_bytes()
            path.write_bytes(original + b"\n")
            try:
                with self.subTest(path=relative), self.assertRaises(ValueError):
                    qualification.admit_algorithm_inputs(self.repo)
            finally:
                path.write_bytes(original)


if __name__ == "__main__":
    unittest.main()
