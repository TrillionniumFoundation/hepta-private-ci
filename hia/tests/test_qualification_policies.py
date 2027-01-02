#!/usr/bin/env python3
"""Replay parent admission; these fixtures do not execute product tests."""
import copy
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "hia"))
import qualification_evidence_policy as evidence
import qualification_eval_policy as evaluation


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


class SourceBindingTests(unittest.TestCase):
    def test_evidence_rejects_changed_child_exit_and_parent_replay_assertions(self):
        raw = (REPO / evidence.SOURCE_PATH).read_bytes()
        data, selected, cases, log = fixture(evidence)
        changes = (
            (b"std::process::exit(73)", b"std::process::exit(74)"),
            (b"status.code(), Some(73)", b"status.code(), Some(74)"),
            (b"delivery.lease.fence, 2", b"delivery.lease.fence, 3"),
            (b"unwrap().attempts, 2", b"unwrap().attempts, 3"),
        )
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            path = source / evidence.SOURCE_PATH
            path.parent.mkdir(parents=True)
            path.write_bytes(raw)
            evidence.admit_execution(data, selected, cases, log, source)
            for old, new in changes:
                with self.subTest(changed=old):
                    self.assertEqual(raw.count(old), 1)
                    modified = raw.replace(old, new, 1)
                    self.assertEqual(len(modified), len(raw))
                    path.write_bytes(modified)
                    with self.assertRaisesRegex(ValueError, "parent/child source changed"):
                        evidence.admit_execution(data, selected, cases, log, source)

    def test_eval_rejects_changed_crash_exit_and_transfer_file_assertions(self):
        data, selected, cases, log = fixture(evaluation)
        changes = (
            (b"Some(86)", b"Some(85)"),
            (b"fs::read_dir(&dir).unwrap().count(), 2",
             b"fs::read_dir(&dir).unwrap().count(), 3"),
        )
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            originals = {}
            for relative, _, _ in evaluation.SOURCES:
                path = source / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                originals[relative] = (REPO / relative).read_bytes()
                path.write_bytes(originals[relative])
            evaluation.admit_execution(data, selected, cases, log, source)
            for (relative, _, _), (old, new) in zip(
                    evaluation.SOURCES, changes, strict=True):
                with self.subTest(path=relative):
                    raw = originals[relative]
                    self.assertEqual(raw.count(old), 1)
                    modified = raw.replace(old, new, 1)
                    self.assertEqual(len(modified), len(raw))
                    (source / relative).write_bytes(modified)
                    with self.assertRaisesRegex(ValueError, "parent/child source changed"):
                        evaluation.admit_execution(data, selected, cases, log, source)
                    (source / relative).write_bytes(raw)


if __name__ == "__main__":
    unittest.main()
