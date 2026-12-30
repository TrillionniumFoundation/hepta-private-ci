"""Regression tests for dependency qualification evidence, not native test results."""

import copy
import importlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock
import xml.etree.ElementTree as ET


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
checks = importlib.import_module("hepta_cargo_policy_checks")
with mock.patch.dict(
    os.environ,
    {
        "CARGO_POLICY_EVIDENCE_DIR": str(
            Path(tempfile.gettempdir()) / "hepta-cargo-policy-import-only"
        ),
    },
):
    driver = importlib.import_module("hepta_cargo_policy_proposal")


class InventoryEvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.evidence = Path(temporary.name)
        self.cases = {
            name: vendor["tests"] + checks.INVENTORY["maintained_tests"][name]
            for name, vendor in checks.VENDORS.items()
        }

    def listed(self):
        return {
            "rust-suites": {
                name + "-unit": {
                    "package-name": name,
                    "testcases": {
                        case["runtime_name"]: {
                            "ignored": case["ignored"],
                            "filter-match": {"status": "matches"},
                        }
                        for case in cases
                        if not case["no_github_actions"]
                    },
                }
                for name, cases in self.cases.items()
            }
        }

    def write_list(self, listed):
        checks.write_json(self.evidence / "vendor-test-list.json", listed)
        with redirect_stdout(io.StringIO()):
            checks.verify_list(self.evidence)

    def junit(self, listed):
        root = ET.Element("testsuites")
        for binary, listed_suite in listed["rust-suites"].items():
            suite = ET.SubElement(root, "testsuite", name=binary)
            for name, value in listed_suite["testcases"].items():
                case = ET.SubElement(suite, "testcase", name=name, classname=binary)
                if value["ignored"]:
                    ET.SubElement(case, "skipped")
        return root

    def write_junit(self, root):
        ET.ElementTree(root).write(
            self.evidence / "vendor-tests.junit.xml", encoding="unicode"
        )

    def check_results(self, listed, root):
        self.write_list(listed)
        self.write_junit(root)
        with redirect_stdout(io.StringIO()):
            checks.verify_results(self.evidence)
        return json.loads((self.evidence / "vendor-test-results.json").read_text())

    def test_all_original_and_maintained_cases_bind_uniquely(self):
        listed = self.listed()
        result = self.check_results(listed, self.junit(listed))
        self.assertEqual(result["passed_first_attempt"], 102)
        self.assertEqual(result["passed_after_retry"], 0)
        self.assertEqual(len(result["original_excluded_identities"]), 11)
        self.assertFalse(result["problems"])

    def test_new_compiled_case_is_required_in_list_and_junit(self):
        listed = self.listed()
        suite = next(iter(listed["rust-suites"].values()))
        suite["testcases"]["future_regression"] = {
            "ignored": False,
            "filter-match": {"status": "matches"},
        }
        result = self.check_results(listed, self.junit(listed))
        self.assertEqual(result["passed_first_attempt"], 103)
        root = self.junit(listed)
        first = root.find("testsuite")
        first.remove(first.find("testcase[@name='future_regression']"))
        self.write_junit(root)
        with self.assertRaises(ValueError):
            checks.verify_results(self.evidence)

    def test_missing_ignored_filtered_duplicate_and_unknown_cases_fail(self):
        name = "i18n-config"
        original = next(
            case["runtime_name"]
            for case in checks.VENDORS[name]["tests"]
            if not case["ignored"] and not case["no_github_actions"]
        )
        maintained = checks.INVENTORY["maintained_tests"][name][0]["runtime_name"]
        for corruption in (
            "missing_original",
            "missing_maintained",
            "ignored",
            "filtered",
            "duplicate",
            "unknown_package",
            "additional_ignored",
        ):
            with self.subTest(corruption=corruption):
                listed = self.listed()
                suite = listed["rust-suites"][name + "-unit"]
                if corruption == "missing_original":
                    del suite["testcases"][original]
                elif corruption == "missing_maintained":
                    del suite["testcases"][maintained]
                elif corruption == "ignored":
                    suite["testcases"][original]["ignored"] = True
                elif corruption == "filtered":
                    suite["testcases"][original]["filter-match"]["status"] = "mismatch"
                elif corruption == "duplicate":
                    listed["rust-suites"]["duplicate-bin"] = {
                        "package-name": name,
                        "testcases": {
                            original: copy.deepcopy(suite["testcases"][original])
                        },
                    }
                elif corruption == "unknown_package":
                    listed["rust-suites"]["foreign"] = {
                        "package-name": "foreign",
                        "testcases": {},
                    }
                else:
                    suite["testcases"]["additional_ignored"] = {
                        "ignored": True,
                        "filter-match": {"status": "matches"},
                    }
                with self.assertRaises(ValueError):
                    checks.current_test_inventory(listed)

    def test_original_guards_remain_exclusions(self):
        listed = self.listed()
        for name, cases in self.cases.items():
            for case in cases:
                if case["no_github_actions"]:
                    listed["rust-suites"][name + "-unit"]["testcases"][
                        case["runtime_name"]
                    ] = {
                        "ignored": True,
                        "filter-match": {"status": "matches"},
                    }
        result = self.check_results(listed, self.junit(listed))
        self.assertEqual(result["passed_first_attempt"], 102)
        guarded_name, guarded = next(
            (name, case["runtime_name"])
            for name, cases in self.cases.items()
            for case in cases
            if case["no_github_actions"]
        )
        listed["rust-suites"][guarded_name + "-unit"]["testcases"][guarded][
            "ignored"
        ] = False
        with self.assertRaises(ValueError):
            checks.current_test_inventory(listed)

    def test_junit_identity_and_terminal_status_corruption_fails(self):
        for corruption in (
            "duplicate",
            "classname",
            "missing",
            "skipped",
            "failed",
            "unknown_case",
            "unknown_binary",
            "outside_suite",
            "excluded_pass",
        ):
            with self.subTest(corruption=corruption):
                listed = self.listed()
                self.write_list(listed)
                root = self.junit(listed)
                suite = root.find("testsuite")
                case = next(case for case in suite if case.find("skipped") is None)
                if corruption == "duplicate":
                    suite.append(copy.deepcopy(case))
                elif corruption == "classname":
                    case.set("classname", "other-binary")
                elif corruption == "missing":
                    suite.remove(case)
                elif corruption == "skipped":
                    ET.SubElement(case, "skipped")
                elif corruption == "failed":
                    ET.SubElement(case, "failure", message="real failure")
                elif corruption == "unknown_case":
                    case.set("name", "unknown")
                elif corruption == "unknown_binary":
                    suite.set("name", "unknown")
                elif corruption == "outside_suite":
                    root.append(copy.deepcopy(case))
                else:
                    skipped = next(
                        case
                        for case in root.iter("testcase")
                        if case.find("skipped") is not None
                    )
                    skipped.remove(skipped.find("skipped"))
                self.write_junit(root)
                with self.assertRaises(ValueError):
                    checks.verify_results(self.evidence)

    def test_list_bytes_cannot_change_after_inventory_validation(self):
        listed = self.listed()
        self.write_list(listed)
        self.write_junit(self.junit(listed))
        path = self.evidence / "vendor-test-list.json"
        path.write_text(path.read_text() + "\n")
        with self.assertRaisesRegex(ValueError, "list changed"):
            checks.verify_results(self.evidence)

    def test_original_single_retry_is_recorded_and_extra_retry_is_rejected(self):
        listed = self.listed()
        root = self.junit(listed)
        case = next(
            case for case in root.iter("testcase") if case.find("skipped") is None
        )
        ET.SubElement(case, "flakyFailure", message="first attempt failed")
        result = self.check_results(listed, root)
        self.assertEqual(result["passed_after_retry"], 1)
        self.assertEqual(result["passed_first_attempt"], 101)
        ET.SubElement(case, "flakyFailure", message="second retry")
        self.write_junit(root)
        with self.assertRaises(ValueError):
            checks.verify_results(self.evidence)

    def test_rerun_failure_is_not_success(self):
        listed = self.listed()
        root = self.junit(listed)
        case = next(
            case for case in root.iter("testcase") if case.find("skipped") is None
        )
        ET.SubElement(case, "rerunFailure", message="retry also failed")
        self.write_list(listed)
        self.write_junit(root)
        with self.assertRaises(ValueError):
            checks.verify_results(self.evidence)


class GraphAndBazelEvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "repository"
        self.evidence = Path(temporary.name) / "evidence"
        self.root.mkdir()
        self.evidence.mkdir()
        self.harness = self.evidence / "vendor-harness"
        self.harness.mkdir()
        patch = mock.patch.object(checks, "ROOT", self.root)
        patch.start()
        self.addCleanup(patch.stop)
        self.production = {
            "workspace_root": str(self.root / "codex-rs"),
            "workspace_members": ["production:i18n-config"],
            "packages": [],
            "resolve": {"nodes": []},
        }
        self.copied = {
            "workspace_root": str(self.harness),
            "workspace_members": [],
            "packages": [],
            "resolve": {"nodes": []},
        }
        lock = ""
        patches = "[workspace]\nmembers=[]\n\n[patch.crates-io]\n"
        hashes = {}
        for name, vendor in checks.VENDORS.items():
            version = vendor["directory"].removeprefix(name + "-")
            directory = self.root / "codex-rs/third_party" / vendor["directory"]
            copied_directory = self.harness / vendor["directory"]
            for current in (directory, copied_directory):
                (current / "src").mkdir(parents=True)
                (current / "Cargo.toml").write_text(
                    f'[package]\nname="{name}"\nversion="{version}"\nedition="2018"\n'
                )
                (current / "src/lib.rs").write_text("pub fn dependency_fixture() {}\n")
            patches += f'{name}={{path="third_party/{vendor["directory"]}"}}\n'
            hashes[name] = checks.source_hashes(directory)
            lock += f'\n[[package]]\nname="{name}"\nversion="{version}"\n'
            for prefix, metadata, path in (
                ("production", self.production, directory),
                ("harness", self.copied, copied_directory),
            ):
                identity = prefix + ":" + name
                metadata["packages"].append(
                    {
                        "id": identity,
                        "name": name,
                        "version": version,
                        "source": None,
                        "manifest_path": str(path / "Cargo.toml"),
                    }
                )
                metadata["resolve"]["nodes"].append(
                    {
                        "id": identity,
                        "features": [] if name == "i18n-config" else ["crypto-rust"],
                        "deps": [
                            {
                                "pkg": "registry:dependency",
                                "dep_kinds": [{"kind": None}],
                            }
                        ],
                    }
                )
                if prefix == "harness":
                    metadata["workspace_members"].append(identity)
        source = "registry+https://github.com/rust-lang/crates.io-index"
        for metadata in (self.production, self.copied):
            metadata["packages"].append(
                {
                    "id": "registry:dependency",
                    "name": "dependency-one",
                    "version": "1.2.3",
                    "source": source,
                }
            )
            metadata["resolve"]["nodes"].append(
                {
                    "id": "registry:dependency",
                    "features": [],
                    "deps": [],
                }
            )
        lock += f'\n[[package]]\nname="dependency-one"\nversion="1.2.3"\nsource="{source}"\nchecksum="{"a" * 64}"\n'
        lock += '\n[[package]]\nname="keyring-core"\nversion="1.0.0"\n'
        (self.root / "codex-rs/Cargo.toml").write_text(patches)
        (self.root / "codex-rs/Cargo.lock").write_text(lock)
        (self.harness / "Cargo.lock").write_text(lock)
        checks.write_json(self.evidence / "harness-source-hashes.json", hashes)
        self.write_metadata()

    def write_metadata(self):
        checks.write_json(self.evidence / "metadata.json", self.production)
        checks.write_json(self.evidence / "harness-metadata.json", self.copied)

    def graph(self):
        with redirect_stdout(io.StringIO()):
            checks.verify_graph(self.evidence)

    def bazel_document(self):
        document = ET.Element("query")
        for name, vendor in checks.VENDORS.items():
            local = name == "i18n-config"
            prefix = "//codex-rs/third_party/" + vendor["directory"] + ":"
            target = (
                prefix + name
                if local
                else "@generated_" + name.replace("-", "_") + "//:" + name
            )
            root = ET.SubElement(
                document,
                "rule",
                name="@crates//:" + vendor["directory"],
                **{"class": "alias"},
            )
            ET.SubElement(
                root,
                "label",
                name="actual",
                value=prefix + vendor["directory"] if local else target,
            )
            if local:
                alias = ET.SubElement(
                    document,
                    "rule",
                    name=prefix + vendor["directory"],
                    **{"class": "alias"},
                )
                ET.SubElement(alias, "label", name="actual", value=target)
            library = ET.SubElement(
                document, "rule", name=target, **{"class": "rust_library"}
            )
            ET.SubElement(
                library, "string", name="crate_name", value=name.replace("-", "_")
            )
            if local:
                ET.SubElement(library, "string", name="edition", value="2018")
                sources = ET.SubElement(library, "list", name="srcs")
                ET.SubElement(sources, "label", value=prefix + "src/lib.rs")
            else:
                ET.SubElement(
                    library,
                    "string",
                    name="version",
                    value=vendor["directory"].removeprefix(name + "-"),
                )
                features = ET.SubElement(library, "list", name="crate_features")
                ET.SubElement(features, "string", value="crypto-rust")
            deps = ET.SubElement(library, "list", name="deps")
            ET.SubElement(deps, "label", value="@crates//:dependency-one-1.2.3")
        return document

    def bazel(self, document):
        ET.ElementTree(document).write(
            self.evidence / "bazel-vendor-libraries.xml", encoding="unicode"
        )
        with redirect_stdout(io.StringIO()):
            checks.verify_bazel_generated(self.evidence)

    def test_exact_copied_graph_accepts_current_workspace_roles(self):
        self.graph()
        report = json.loads(
            (self.evidence / "normal-graph-comparison.json").read_text()
        )
        self.assertTrue(
            report["selected_local_sources"]["i18n-config"][
                "production_workspace_member"
            ]
        )
        self.assertFalse(
            report["selected_local_sources"]["secret-service"][
                "production_workspace_member"
            ]
        )

    def test_changed_copied_source_fails(self):
        directory = checks.VENDORS["secret-service"]["directory"]
        (self.harness / directory / "src/lib.rs").write_text("pub fn changed() {}\n")
        with self.assertRaisesRegex(ValueError, "source changed"):
            self.graph()

    def test_new_normal_version_or_source_cannot_enter_copied_graph(self):
        original = copy.deepcopy(self.copied)
        for field, value in (
            ("version", "9.9.9"),
            ("source", "registry+https://different.example/index"),
        ):
            with self.subTest(field=field):
                self.copied = copy.deepcopy(original)
                self.copied["packages"][-1][field] = value
                self.write_metadata()
                with self.assertRaises(ValueError):
                    self.graph()

    def test_checksum_difference_fails_even_with_same_package_identity(self):
        path = self.harness / "Cargo.lock"
        path.write_text(path.read_text().replace("a" * 64, "b" * 64))
        with self.assertRaises(ValueError):
            self.graph()

    def test_missing_encrypted_backend_in_either_graph_fails(self):
        for which in ("production", "harness"):
            with self.subTest(which=which):
                metadata = self.production if which == "production" else self.copied
                node = next(
                    node
                    for node in metadata["resolve"]["nodes"]
                    if node["id"].endswith(":secret-service")
                )
                before = node["features"]
                node["features"] = []
                self.write_metadata()
                with self.assertRaisesRegex(ValueError, "backend"):
                    self.graph()
                node["features"] = before
                self.write_metadata()

    def test_missing_or_extra_harness_membership_fails(self):
        self.copied["workspace_members"].pop()
        self.write_metadata()
        with self.assertRaisesRegex(ValueError, "Harness membership"):
            self.graph()

    def test_current_lock_passes_and_retired_resolution_fails(self):
        with redirect_stdout(io.StringIO()):
            checks.verify_lock(self.evidence)
        path = self.root / "codex-rs/Cargo.lock"
        path.write_text(
            path.read_text()
            + '\n[[package]]\nname="rustls-webpki"\nversion="0.103.15"\n'
        )
        with self.assertRaises(ValueError):
            checks.verify_lock(self.evidence)

    def test_bazel_accepts_local_i18n_and_two_generated_libraries(self):
        document = self.bazel_document()
        self.bazel(document)
        report = json.loads(
            (self.evidence / "bazel-generated-library-check.json").read_text()
        )
        self.assertEqual(
            report["libraries"]["i18n-config"]["role"], "local_workspace_library"
        )
        self.assertEqual(
            report["libraries"]["secret-service"]["role"],
            "generated_path_patch_library",
        )
        self.assertIsNone(report["libraries"]["i18n-config"]["bazel_version_attribute"])

    def test_bazel_rejects_wrong_alias_identity_dependencies_or_backend(self):
        for corruption in (
            "cycle",
            "missing_alias",
            "wrong_kind",
            "wrong_version",
            "wrong_dependency",
            "missing_backend",
            "wrong_source",
            "duplicate_rule",
        ):
            with self.subTest(corruption=corruption):
                document = self.bazel_document()
                local_alias = next(
                    rule
                    for rule in document
                    if rule.get("name").startswith("//")
                    and rule.get("class") == "alias"
                )
                local_library = next(
                    rule
                    for rule in document
                    if rule.get("name").startswith("//")
                    and rule.get("class") == "rust_library"
                )
                external = next(
                    rule
                    for rule in document
                    if rule.get("name").startswith("@generated")
                    and rule.get("class") == "rust_library"
                )
                if corruption == "cycle":
                    local_alias.find("label").set("value", local_alias.get("name"))
                elif corruption == "missing_alias":
                    document.remove(local_alias)
                elif corruption == "wrong_kind":
                    external.set("class", "filegroup")
                elif corruption == "wrong_version":
                    external.find("string[@name='version']").set("value", "999.0.0")
                elif corruption == "wrong_dependency":
                    external.find("list[@name='deps']/label").set(
                        "value", "@crates//:dependency-one-9.9.9"
                    )
                elif corruption == "missing_backend":
                    external.remove(external.find("list[@name='crate_features']"))
                elif corruption == "wrong_source":
                    local_library.find("list[@name='srcs']/label").set(
                        "value", "//foreign:lib.rs"
                    )
                else:
                    document.append(copy.deepcopy(external))
                with self.assertRaises(ValueError):
                    self.bazel(document)

    def test_bazel_rejects_reversing_current_workspace_roles(self):
        for members in (
            [],
            self.production["workspace_members"] + ["production:secret-service"],
        ):
            with self.subTest(members=members):
                original = self.production["workspace_members"]
                self.production["workspace_members"] = members
                self.write_metadata()
                with self.assertRaises(ValueError):
                    self.bazel(self.bazel_document())
                self.production["workspace_members"] = original
                self.write_metadata()


class DriverEvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.root = self.base / "repository"
        self.evidence = self.base / "evidence"
        self.root.mkdir()
        self.evidence.mkdir()
        (self.root / "input.txt").write_text("current source\n")
        for name, value in (
            ("ROOT", self.root),
            ("EVIDENCE", self.evidence),
            ("SOURCE_FILES", {"input.txt"}),
            ("SOURCE_ROOTS", ()),
        ):
            patch = mock.patch.object(driver, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.identity = {
            "commit": "a" * 40,
            "tree": "b" * 40,
            "parents": [],
            "dirty": False,
        }
        self.source = {
            "source_identity": self.identity,
            "input_files": driver.state(),
            "scope": "Helper regression fixture only",
            "command_plan": [],
        }
        self.write_source()

    def write_source(self):
        checks.write_json(self.evidence / "source.json", self.source)

    def record(self, name="fixture", code="print('helper fixture')"):
        return {
            "name": name,
            "argv": [sys.executable, "-c", code],
            "cwd": str(self.root),
            "requires": [],
            "status": "not_started",
            "exit_code": None,
            "log": name + ".log",
            "stdout_artifact": None,
        }

    def save_plan(self, records):
        driver.save(records)
        self.source["command_plan"] = [
            {key: record[key] for key in driver.PLAN_FIELDS} for record in records
        ]
        self.write_source()

    def run_record(self, name="fixture"):
        with redirect_stdout(io.StringIO()):
            return driver.execute(name)

    def prepare_harness(self):
        harness = self.evidence / "vendor-harness"
        harness.mkdir(exist_ok=True)
        for name in (
            "Cargo.toml",
            "Cargo.lock",
            "rust-toolchain.toml",
            "justfile",
            ".config/nextest.toml",
        ):
            path = harness / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture\n")
        for vendor in checks.VENDORS.values():
            path = harness / vendor["directory"] / "src/lib.rs"
            path.parent.mkdir(parents=True)
            path.write_text("pub fn fixture() {}\n")
        checks.write_json(
            self.evidence / "harness-frozen-inputs.json", driver.harness_state()
        )
        return harness

    def test_command_runs_once_and_retains_original_exit(self):
        self.save_plan([self.record()])
        self.assertTrue(self.run_record())
        self.assertEqual(driver.commands()[0]["exit_code"], 0)
        with self.assertRaisesRegex(ValueError, "only once"):
            self.run_record()

    def test_zero_exit_cannot_hide_source_mutation(self):
        code = "from pathlib import Path; Path('input.txt').write_text('changed')"
        self.save_plan([self.record(code=code)])
        self.assertFalse(self.run_record())
        record = driver.commands()[0]
        self.assertEqual(record["exit_code"], 0)
        self.assertEqual(record["status"], "failed")
        self.assertIn("inputs changed", record["error"])

    def test_changed_source_blocks_command_before_execution(self):
        self.save_plan(
            [
                self.record(
                    code="from pathlib import Path; Path('should-not-exist').touch()"
                )
            ]
        )
        (self.root / "input.txt").write_text("changed")
        self.assertFalse(self.run_record())
        self.assertFalse((self.root / "should-not-exist").exists())

    def test_frozen_harness_source_mutation_fails(self):
        harness = self.prepare_harness()
        target = harness / checks.VENDORS["secret-service"]["directory"] / "src/lib.rs"
        code = f"from pathlib import Path; Path({str(target)!r}).write_text('changed')"
        self.save_plan([self.record(code=code)])
        self.assertFalse(self.run_record())
        self.assertIn("Frozen harness", driver.commands()[0]["error"])

    def test_stale_future_dated_junit_is_removed_and_cannot_pass(self):
        harness = self.prepare_harness()
        checks.write_json(
            self.evidence / "harness-metadata.json", {"workspace_root": str(harness)}
        )
        junit = harness / "target/nextest/local/junit.xml"
        junit.parent.mkdir(parents=True)
        junit.write_text("<testsuites/>")
        os.utime(junit, (4102444800, 4102444800))
        self.save_plan([self.record(name="vendor-tests")])
        self.assertFalse(self.run_record("vendor-tests"))
        self.assertFalse(junit.exists())
        self.assertEqual(driver.commands()[0]["status"], "failed")
        self.assertIn("previous_junit_sha256", driver.commands()[0])

    def test_fresh_junit_receipt_is_copied_without_claiming_case_validation(self):
        harness = self.prepare_harness()
        checks.write_json(
            self.evidence / "harness-metadata.json", {"workspace_root": str(harness)}
        )
        junit = harness / "target/nextest/local/junit.xml"
        code = (
            "from pathlib import Path; "
            f"p=Path({str(junit)!r}); p.parent.mkdir(parents=True); p.write_text('<testsuites/>')"
        )
        self.save_plan([self.record(name="vendor-tests", code=code)])
        self.assertTrue(self.run_record("vendor-tests"))
        record = driver.commands()[0]
        self.assertTrue(record["junit_collection"]["fresh"])
        self.assertEqual(
            (self.evidence / "vendor-tests.junit.xml").read_text(), "<testsuites/>"
        )
        self.assertFalse((self.evidence / "vendor-test-results.json").exists())

    def test_harness_escaping_junit_path_is_rejected(self):
        harness = self.prepare_harness()
        checks.write_json(
            self.evidence / "harness-metadata.json", {"workspace_root": str(harness)}
        )
        outside = self.base / "outside-target"
        outside.mkdir()
        (harness / "target").symlink_to(outside, target_is_directory=True)
        self.save_plan([self.record(name="vendor-tests")])
        with self.assertRaisesRegex(ValueError, "escape"):
            self.run_record("vendor-tests")

    def test_successful_commands_do_not_hide_incomplete_or_mutated_evidence(self):
        self.prepare_harness()
        for corruption in ("plan", "source_identity", "not_completed", "harness"):
            with self.subTest(corruption=corruption):
                record = self.record()
                record["status"] = "passed"
                self.save_plan([record])
                actual = copy.deepcopy(self.identity)
                if corruption == "plan":
                    changed = driver.commands()
                    changed[0]["argv"].append("changed")
                    driver.save(changed)
                elif corruption == "source_identity":
                    actual["dirty"] = True
                elif corruption == "not_completed":
                    changed = driver.commands()
                    changed[0]["status"] = "running"
                    driver.save(changed)
                else:
                    target = self.evidence / "vendor-harness/Cargo.lock"
                    target.write_text("changed")
                with mock.patch.object(driver, "identity", return_value=actual):
                    driver.collect()
                result = json.loads((self.evidence / "qualification.json").read_text())
                self.assertFalse(result["scoped_current_source_qualified"])
                self.assertFalse(result["repository_all_gates_qualified"])

    def test_initialize_rejects_dirty_or_different_source_before_writing_evidence(self):
        for actual in (
            {**self.identity, "dirty": True},
            {**self.identity, "commit": "c" * 40},
        ):
            with self.subTest(actual=actual):
                destination = self.base / "initialization"
                with (
                    mock.patch.object(driver, "EVIDENCE", destination),
                    mock.patch.object(driver, "identity", return_value=actual),
                    mock.patch.dict(os.environ, {"SOURCE_SHA": "a" * 40}),
                ):
                    with self.assertRaisesRegex(ValueError, "clean immutable"):
                        driver.initialize()
                self.assertFalse(destination.exists())

    def test_initialize_rejects_evidence_inside_source(self):
        with mock.patch.object(driver, "EVIDENCE", self.root / "evidence"):
            with self.assertRaisesRegex(ValueError, "outside the checkout"):
                driver.initialize()


if __name__ == "__main__":
    unittest.main()
