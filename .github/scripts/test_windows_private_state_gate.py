#!/usr/bin/env python3

import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import xml.etree.ElementTree as ET

from run_windows_private_state import BAO_LEASE_REQUIRED_TESTS
from run_windows_private_state import DURABLE_PUBLICATION_REQUIRED_TESTS
from run_windows_private_state import MINIMUM_SUITE_TESTS
from run_windows_private_state import TLS_REQUIRED_TESTS
from run_windows_private_state import TLS_SOURCE_PATH
from run_windows_private_state import junit_report_path
from run_windows_private_state import native_environment
from run_windows_private_state import validate_junit
from run_windows_private_state import validate_native_target
from run_windows_private_state import validate_tls_source


def complete_report() -> ET.Element:
    root = ET.Element("testsuites", tests="53")
    for name, count in MINIMUM_SUITE_TESTS.items():
        suite = ET.SubElement(root, "testsuite", name=name, tests=str(count))
        for number in range(count):
            ET.SubElement(suite, "testcase", name=f"native_case_{number}")
    return root


class NativeQualificationEvidenceTests(unittest.TestCase):
    def test_junit_store_is_relative_to_workspace_and_rejects_changed_configuration(
        self,
    ):
        config = {"profile": {"local": {"junit": {"path": "junit.xml"}}}}
        workspace = Path("workspace")
        with patch.dict("os.environ", {"CARGO_TARGET_DIR": "separate-build-cache"}):
            self.assertEqual(
                junit_report_path(workspace, config),
                workspace / "target/nextest/local/junit.xml",
            )
        for changed in ({}, dict(config, store={"dir": "different-store"})):
            with self.subTest(config=changed):
                with self.assertRaises(RuntimeError):
                    junit_report_path(workspace, changed)

    def test_complete_native_suite_is_accepted(self):
        self.assertEqual(validate_junit(complete_report()), MINIMUM_SUITE_TESTS)

    def test_empty_or_missing_native_targets_fail(self):
        for report in (ET.Element("testsuites", tests="0"), complete_report()):
            if len(report):
                report.remove(report[-1])
            with self.subTest(report=ET.tostring(report)):
                with self.assertRaises(ValueError):
                    validate_junit(report)

    def test_omitted_tests_cannot_be_hidden_by_reported_totals(self):
        report = complete_report()
        report[0].remove(report[0][-1])
        with self.assertRaises(ValueError):
            validate_junit(report)

    def test_duplicate_or_unrelated_suites_fail(self):
        for name in ("codex-hepta-control-plane", next(iter(MINIMUM_SUITE_TESTS))):
            report = complete_report()
            report[-1].set("name", name)
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    validate_junit(report)

    def test_duplicate_test_names_fail(self):
        report = complete_report()
        report[0][1].set("name", report[0][0].get("name"))
        with self.assertRaises(ValueError):
            validate_junit(report)

    def test_failed_skipped_disabled_and_retried_evidence_fails(self):
        for tag in (
            "failure",
            "error",
            "skipped",
            "flakyFailure",
            "flakyError",
            "rerunFailure",
            "rerunError",
        ):
            report = complete_report()
            ET.SubElement(report[0][0], tag)
            with self.subTest(tag=tag):
                with self.assertRaises(ValueError):
                    validate_junit(report)
        for attribute in ("failures", "errors", "skipped", "disabled"):
            for target in ("root", "suite"):
                report = complete_report()
                element = report if target == "root" else report[0]
                element.set(attribute, "1")
                with self.subTest(attribute=attribute, target=target):
                    with self.assertRaises(ValueError):
                        validate_junit(report)

    def test_inconsistent_totals_fail(self):
        for element in (0, None):
            report = complete_report()
            target = report if element is None else report[element]
            target.set("tests", "99")
            with self.subTest(element=element):
                with self.assertRaises(ValueError):
                    validate_junit(report)

    def test_new_tests_are_allowed_without_reducing_existing_minimums(self):
        report = complete_report()
        ET.SubElement(report[0], "testcase", name="new_native_contract")
        report[0].set("tests", "42")
        report.set("tests", "54")
        expected = dict(MINIMUM_SUITE_TESTS)
        expected[next(iter(expected))] = 42
        self.assertEqual(validate_junit(report), expected)

    def test_other_hosts_are_rejected_before_starting_any_command(self):
        with (
            patch.object(sys, "platform", "linux"),
            patch("subprocess.check_output") as command,
        ):
            with self.assertRaises(RuntimeError):
                native_environment()
            command.assert_not_called()

    def test_filtered_identity_gate_requires_its_own_cases(self):
        report = ET.Element("testsuites", tests="1")
        suite = ET.SubElement(report, "testsuite", name="codex-utils-path", tests="1")
        ET.SubElement(suite, "testcase", name="file_identity_windows::tests::retained")
        self.assertEqual(
            validate_junit(
                report, {"codex-utils-path": 1}, prefix="file_identity_windows::tests::"
            ),
            {"codex-utils-path": 1},
        )
        with self.assertRaises(ValueError):
            validate_junit(
                report, {"codex-utils-path": 5}, prefix="file_identity_windows::tests::"
            )
        suite[0].set("name", "unrelated_test")
        with self.assertRaises(ValueError):
            validate_junit(
                report, {"codex-utils-path": 1}, prefix="file_identity_windows::tests::"
            )

    def test_tls_gate_requires_every_named_regression(self):
        report = ET.Element("testsuites", tests="18")
        suite = ET.SubElement(report, "testsuite", name="codex-http-client", tests="18")
        for name in sorted(TLS_REQUIRED_TESTS):
            ET.SubElement(suite, "testcase", name=name)
        expected = {"codex-http-client": 18}
        self.assertEqual(
            validate_junit(report, expected, required_cases=TLS_REQUIRED_TESTS),
            expected,
        )
        suite[0].set("name", "tls_backend_fallback::tests::different_case")
        with self.assertRaises(ValueError):
            validate_junit(report, expected, required_cases=TLS_REQUIRED_TESTS)

    def test_durable_publication_gate_requires_executed_named_cases(self):
        expected = {"codex-utils-path": len(DURABLE_PUBLICATION_REQUIRED_TESTS)}
        report = ET.Element("testsuites", tests=str(sum(expected.values())))
        suite = ET.SubElement(
            report, "testsuite", name="codex-utils-path", tests=report.get("tests")
        )
        for name in sorted(DURABLE_PUBLICATION_REQUIRED_TESTS):
            ET.SubElement(suite, "testcase", name=name)
        self.assertEqual(
            validate_junit(
                report,
                expected,
                prefix="durable_publish::tests::",
                required_cases=DURABLE_PUBLICATION_REQUIRED_TESTS,
            ),
            expected,
        )
        for mutation in ("omitted", "substituted", "skipped", "rerunFailure"):
            changed = ET.fromstring(ET.tostring(report))
            if mutation == "omitted":
                changed[0].remove(changed[0][0])
                changed[0].set("tests", str(len(changed[0])))
                changed.set("tests", str(len(changed[0])))
            elif mutation == "substituted":
                changed[0][0].set("name", "durable_publish::tests::different_case")
            else:
                ET.SubElement(changed[0][0], mutation)
            with self.subTest(mutation=mutation):
                with self.assertRaises(ValueError):
                    validate_junit(
                        changed,
                        expected,
                        prefix="durable_publish::tests::",
                        required_cases=DURABLE_PUBLICATION_REQUIRED_TESTS,
                    )

    def test_bao_lease_gate_requires_all_executed_named_cases(self):
        expected = {"codex-hepta-bao-adapter": len(BAO_LEASE_REQUIRED_TESTS)}
        report = ET.Element("testsuites", tests=str(sum(expected.values())))
        suite = ET.SubElement(
            report,
            "testsuite",
            name="codex-hepta-bao-adapter",
            tests=report.get("tests"),
        )
        for name in sorted(BAO_LEASE_REQUIRED_TESTS):
            ET.SubElement(suite, "testcase", name=name)
        self.assertEqual(
            validate_junit(
                report,
                expected,
                prefix=(
                    "lease_lifecycle::tests::",
                    "lease_lifecycle::indeterminate_tests::",
                ),
                required_cases=BAO_LEASE_REQUIRED_TESTS,
            ),
            expected,
        )
        for mutation in ("omitted", "substituted", "skipped", "rerunFailure"):
            changed = ET.fromstring(ET.tostring(report))
            if mutation == "omitted":
                changed[0].remove(changed[0][0])
                changed[0].set("tests", str(len(changed[0])))
                changed.set("tests", str(len(changed[0])))
            elif mutation == "substituted":
                changed[0][0].set("name", "lease_lifecycle::tests::different_case")
            else:
                ET.SubElement(changed[0][0], mutation)
            with self.subTest(mutation=mutation):
                with self.assertRaises(ValueError):
                    validate_junit(
                        changed,
                        expected,
                        prefix=(
                            "lease_lifecycle::tests::",
                            "lease_lifecycle::indeterminate_tests::",
                        ),
                        required_cases=BAO_LEASE_REQUIRED_TESTS,
                    )

    def test_target_must_match_native_os_and_fixed_compiler(self):
        compiler = "release: 1.96.0\nhost: x86_64-pc-windows-msvc\n"
        validate_native_target(
            "x86_64-pc-windows-msvc", {"architecture": "X64"}, compiler
        )
        validate_native_target(
            "aarch64-pc-windows-msvc", {"architecture": "Arm64"}, compiler
        )
        for target, architecture, rustc in (
            ("aarch64-pc-windows-msvc", "X64", compiler),
            ("x86_64-pc-windows-msvc", "Arm64", compiler),
            ("x86_64-unknown-linux-gnu", "X64", compiler),
            ("x86_64-pc-windows-msvc", "X64", compiler.replace("1.96.0", "1.95.0")),
            (
                "x86_64-pc-windows-msvc",
                "X64",
                compiler.replace("pc-windows-msvc", "unknown-linux-gnu"),
            ),
        ):
            with self.subTest(target=target, architecture=architecture, compiler=rustc):
                with self.assertRaises(RuntimeError):
                    validate_native_target(
                        target, {"architecture": architecture}, rustc
                    )

    def test_tls_source_cannot_be_missing_or_resolve_to_registry(self):
        workspace = {"patch": {"crates-io": {"native-tls": {"path": TLS_SOURCE_PATH}}}}
        package = {"name": "native-tls", "version": "0.2.14"}
        validate_tls_source(workspace, {"package": [package]})
        for manifest, packages in (
            ({}, [package]),
            (
                {"patch": {"crates-io": {"native-tls": {"path": "different-source"}}}},
                [package],
            ),
            (workspace, []),
            (
                workspace,
                [
                    dict(
                        package,
                        source="registry+https://github.com/rust-lang/crates.io-index",
                    )
                ],
            ),
            (workspace, [dict(package, version="0.2.15")]),
            (workspace, [package, package]),
        ):
            with self.subTest(manifest=manifest, packages=packages):
                with self.assertRaises(RuntimeError):
                    validate_tls_source(manifest, {"package": packages})


if __name__ == "__main__":
    unittest.main()
