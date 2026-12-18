#!/usr/bin/env python3
"""Exercise matrix routing and fail-closed admission with real JSON/XML evidence."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "hia"))
import validate
import validation_matrix as matrix


class MatrixTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.data = {"lock": {"revision": "a" * 40}, "domain_abi_modules": [],
                     "platform_components": [], "platform_count": 0, "link_owners": [],
                     "owners": [{"package": "codex-utils-string", "modules": ["unified_diff"]}]}
        for relative in ("hia/toolchain.json", "hia/joint_module_roles.json", "hia/validate.py",
                         "hia/validation_matrix.py", "hia/consumer_manifest.py",
                         "codex-rs/Cargo.lock", "codex-rs/rust-toolchain.toml",
                         "hia/native_elf_naming.selection.json"):
            path = self.repo / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture\n")
        self.git("init", "-q")
        self.git("add", ".")
        self.git("-c", "user.name=HIA fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "-qm", "input fixture")
        self.source = validate.source_state(self.repo)
        self.paths = [self.root / mode / "summary.json" for mode in matrix.MODES]
        self.write_pair()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args], text=True).strip()

    def write_pair(self, native_elf_naming=False):
        self.summaries = []
        for mode, path in zip(matrix.MODES, self.paths):
            root = path.parent
            for name in ("logs", "reports"):
                (root / name).mkdir(parents=True, exist_ok=True)
            plan = matrix.plan(self.data, mode, True, native_elf_naming=native_elf_naming)
            rows = {name: {"name": name, "status": "passed", "result": {}} for name in plan["stages"]}
            for name, key in plan["reports"].items():
                report = root / "reports" / (name + ".json")
                value = {"passed": True, "skipped": 0, key: 1}
                if name == "runtime-fsync-probe":
                    report = root / "runtime-fsync/probe.json"
                    report.parent.mkdir(exist_ok=True)
                    value = {"status": "passed", "skipped": 0, "checks": [{"passed": True}] * 9}
                report.write_text(json.dumps(value))
                rows[name]["result"] = validate.positive_report(report, key)
            for name in plan["junit"]:
                report = root / "reports" / (name + ".xml")
                report.write_text('<testsuites><testsuite tests="1"><testcase classname="unit" '
                                  'name="executed"/></testsuite></testsuites>')
                log = root / "logs" / (name + ".stderr")
                log.write_text("Summary: 1 test run: 1 passed, 0 skipped\n")
                rows[name]["result"] = validate.junit_result(report, log)
            bound = matrix.identity(self.repo, self.data, self.source)
            rows["source"]["result"] = self.source
            rows["manifest"]["result"] = self.data
            rows["input-identity"]["result"] = bound
            rows["hepta-source"]["result"] = {"revision": "a" * 40, "tree": "b" * 40, "status": ""}
            rows["rustc"]["result"] = {"sha256": "c" * 64, "version": "rustc fixture"}
            rows["inputs-unchanged"]["result"] = {"unchanged": True}
            if mode == "native":
                rows["policy-admission"]["result"] = {"consumer_artifacts": 1}
            summary = {"schema": "codex.hia.validation.v1", "status": "passed",
                       "whole_product_qualified": False, "consumer_mode": mode,
                       "input_identity": bound, "plan": plan, "stages": list(rows.values())}
            if native_elf_naming:
                summary["native_elf_naming_selection"] = {
                    "path": str(self.repo / "hia/native_elf_naming.selection.json"),
                    "sha256": matrix.digest(self.repo / "hia/native_elf_naming.selection.json")}
            rows["plan-coverage"]["result"] = matrix.coverage(summary, plan)
            self.summaries.append(summary)
        self.save()

    def save(self):
        for path, summary in zip(self.paths, self.summaries):
            path.write_text(json.dumps(summary))

    def admit(self, paths=None, job_result="success", revision=None, native_elf_naming=False):
        self.save()
        with patch.object(validate, "manifest", return_value=self.data):
            return matrix.admit_pair(self.repo, paths if paths is not None else self.paths,
                                     revision or self.source["revision"], job_result,
                                     native_elf_naming=native_elf_naming)

    def row(self, name, mode=0):
        return next(row for row in self.summaries[mode]["stages"] if row["name"] == name)

    def test_complete_pair_rechecks_real_reports(self):
        result = self.admit()
        self.assertEqual((result["status"], result["consumer_modes"], result["whole_product_qualified"]),
                         ("passed", ["default", "native"], False))

    def test_missing_duplicate_or_wrong_mode_and_job_result_fail(self):
        for paths in ([], self.paths[:1], [self.paths[0], self.paths[0]]):
            with self.subTest(paths=paths), self.assertRaises(ValueError):
                self.admit(paths)
        for status in ("failure", "cancelled", "skipped", ""):
            with self.subTest(status=status), self.assertRaises(ValueError):
                self.admit(job_result=status)
        with self.assertRaises(ValueError):
            self.admit(revision="d" * 40)

    def test_passed_top_level_cannot_hide_stage_failures_or_missing_work(self):
        original = copy.deepcopy(self.summaries)
        for status in ("failed", "blocked", "running", "cancelled", "skipped"):
            self.summaries = copy.deepcopy(original)
            self.row("default-codex-utils-string")["status"] = status
            with self.subTest(status=status), self.assertRaises(ValueError):
                self.admit()
        for mutation in ("missing", "duplicate", "zero-tests", "nonzero-exit"):
            self.summaries = copy.deepcopy(original)
            rows = self.summaries[0]["stages"]
            if mutation == "missing":
                rows.remove(self.row("default-codex-utils-string"))
            elif mutation == "duplicate":
                rows.append(copy.deepcopy(rows[0]))
            elif mutation == "zero-tests":
                self.row("default-codex-utils-string")["result"]["tests"] = 0
            else:
                self.row("native-build")["returncode"] = 1
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.admit()

    def test_commit_tree_lock_and_source_receipt_mismatches_fail(self):
        original = copy.deepcopy(self.summaries)
        for field in ("revision", "tree", "lock", "source", "manifest"):
            self.summaries = copy.deepcopy(original)
            value = self.summaries[1]["input_identity"]
            if field in ("revision", "tree"):
                value["source"][field] = "d" * 40
            elif field == "lock":
                value["files"]["codex-rs/Cargo.lock"] = "d" * 64
            elif field == "source":
                value["files"]["hia/validate.py"] = "d" * 64
            else:
                value["manifest_sha256"] = "d" * 64
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.admit()

    def test_xml_skip_failure_and_zero_cases_fail_even_with_updated_hash(self):
        for child in ("<skipped/>", "<failure/>", "<error/>", "zero"):
            self.write_pair()
            name = "default-codex-utils-string"
            path = self.paths[0].parent / "reports" / (name + ".xml")
            xml = ('<testsuites><testsuite tests="0"/></testsuites>' if child == "zero" else
                   '<testsuites><testsuite tests="1"><testcase classname="unit" name="executed">'
                   + child + '</testcase></testsuite></testsuites>')
            path.write_text(xml)
            self.row(name)["result"]["sha256"] = matrix.digest(path)
            with self.subTest(child=child), self.assertRaises(ValueError):
                self.admit()
        self.write_pair()
        log = self.paths[0].parent / "logs/default-codex-utils-string.stderr"
        log.write_text("1 passed, 2 skipped\n")
        with self.assertRaises(ValueError):
            self.admit()

    def test_abi_and_evidence_bytes_cannot_be_replaced_by_passed_flags(self):
        name = "build-receipt"
        path = self.paths[0].parent / "reports" / (name + ".json")
        for value in ({"passed": True, "checks": 0}, {"passed": True, "checks": 1, "skipped": 1}):
            self.write_pair()
            path.write_text(json.dumps(value))
            self.row(name)["result"]["sha256"] = matrix.digest(path)
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.admit()
        self.write_pair()
        (self.paths[0].parent / "reports/default-codex-utils-string.xml").unlink()
        with self.assertRaises(FileNotFoundError):
            self.admit()

    def test_current_manifest_modes_cover_the_same_union_and_archive_is_explicit(self):
        data = validate.manifest(REPO)
        plans = {mode: matrix.plan(data, mode, True) for mode in ("all", *matrix.MODES)}
        self.assertEqual(set(plans["all"]["stages"]),
                         set(plans["default"]["stages"]) | set(plans["native"]["stages"]))
        self.assertEqual(set(plans["all"]["junit"]),
                         set(plans["default"]["junit"]) | set(plans["native"]["junit"]))
        archive = matrix.plan(data, "default", True, True)
        self.assertEqual(set(archive["stages"]) - set(plans["default"]["stages"]),
                         {"native-archive-budget"})
        for mode in ("all", *matrix.MODES):
            for archived in (False, True):
                with self.subTest(mode=mode, archive=archived):
                    base = matrix.plan(data, mode, True, archived)
                    naming = matrix.plan(data, mode, True, archived, True)
                    self.assertEqual(set(naming["stages"]) - set(base["stages"]),
                                     {"native-elf-naming-budget", "native-elf-remainders-budget"})
                    self.assertEqual(naming["reports"]["native-elf-naming-budget"], "checks")
                    self.assertEqual(naming["reports"]["native-elf-remainders-budget"], "checks")
        for mode in ("", "DEFAULT", "memory"):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                matrix.consumer_modes(mode)

    def test_selected_naming_pair_requires_budget_and_canonical_selection(self):
        self.write_pair(native_elf_naming=True)
        self.assertEqual(self.admit(native_elf_naming=True)["status"], "passed")
        with self.assertRaises(ValueError):
            self.admit()
        original = copy.deepcopy(self.summaries)
        for mutation in ("missing", "zero", "missing-remainders", "zero-remainders",
                         "changed-selection", "missing-selection"):
            self.summaries = copy.deepcopy(original)
            if mutation == "missing":
                self.summaries[0]["stages"].remove(self.row("native-elf-naming-budget"))
            elif mutation == "zero":
                self.row("native-elf-naming-budget")["result"]["checks"] = 0
            elif mutation == "missing-remainders":
                self.summaries[0]["stages"].remove(self.row("native-elf-remainders-budget"))
            elif mutation == "zero-remainders":
                self.row("native-elf-remainders-budget")["result"]["checks"] = 0
            elif mutation == "changed-selection":
                self.summaries[0]["native_elf_naming_selection"]["sha256"] = "0" * 64
            else:
                del self.summaries[0]["native_elf_naming_selection"]
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.admit(native_elf_naming=True)

    def test_actual_validate_routing_keeps_common_gates_and_native_dependencies(self):
        for mode in ("all", *matrix.MODES):
            output = self.root / ("route-" + mode)
            output.mkdir()
            calls = []
            def stage(run, name, command=None, **options):
                result = {"temporary-directory": {"path": str(self.root)}, "manifest": self.data,
                          "rustc": {"path": sys.executable},
                          "nextest-configuration": {"sha256": "fixture"}}.get(name, {})
                item = {"name": name, "status": "passed", "result": result}
                run.summary["stages"].append(item)
                return item
            def owners(run, repo, selected, native, config, environment, dependencies, support):
                calls.append({"native": native, "owners": selected, "env": environment.copy(),
                              "dependencies": [row["name"] for row in dependencies]})
            with patch.object(validate.Run, "stage", stage), \
                 patch.object(validate, "prepare_runtime_support", return_value=None), \
                 patch.object(validate, "owner_tests", owners):
                self.assertEqual(validate.validate(self.repo, output, self.root / "compiler", None,
                                                   consumer_mode=mode), 0)
            selected = matrix.consumer_modes(mode)
            self.assertEqual([row["native"] for row in calls], [value == "native" for value in selected])
            summary = json.loads((output / "summary.json").read_text())
            names = {row["name"] for row in summary["stages"]}
            self.assertTrue({"native-build", "build-receipt", "responses_dispatch-abi",
                             "input-identity", "inputs-unchanged", "plan-coverage"} <= names)
            self.assertEqual("policy-admission" in names, "native" in selected)
            for row in calls:
                self.assertEqual(row["owners"], self.data["owners"])
                self.assertEqual("CODEX_HIA_NATIVE_LIB_DIR" in row["env"], row["native"])
                self.assertEqual("policy-admission" in row["dependencies"], row["native"])

    def test_exec_receipts_replay_after_execution_host_binaries_are_gone(self):
        support = matrix.exec_support
        root = self.root / "transport"
        (root / "logs").mkdir(parents=True)
        (root / "reports").mkdir()
        binary = self.root / "compiled-binary-fixture"
        binary.write_bytes(b"unit inventory input; never executed")
        binary.chmod(0o700)
        names = [*support.TESTS, "ordinary_case"]
        cases = {name: {"kind": "test", "ignored": False, "filter-match": {"status": "matches"}}
                 for name in names}
        data = {"test-count": len(cases), "rust-build-meta": {},
                "rust-suites": {support.BINARY: {"binary-id": support.BINARY,
                "package-name": support.PACKAGE, "binary-path": str(binary),
                "status": "listed", "testcases": cases}}}
        prefix = "default-" + support.PACKAGE
        full_path = root / "logs" / (prefix + "-inventory.stdout")
        full_path.write_text(json.dumps(data))
        full = support.inventory(full_path)
        filtered = copy.deepcopy(data)
        filtered["rust-suites"][support.BINARY]["testcases"]["ordinary_case"]["filter-match"] = {
            "status": "mismatch", "reason": "expression"}
        pair_path = root / "logs" / (prefix + "-skew-inventory.stdout")
        pair_path.write_text(json.dumps(filtered))
        pair = support.inventory(pair_path, full)
        rows = [{"name": prefix + "-inventory", "result": full},
                {"name": prefix + "-skew-inventory", "result": pair}]
        planned = {}
        for layer in ("minimum", "current-smoke", "latest"):
            name = prefix if layer == "minimum" else prefix + "-" + layer
            selected = full if layer == "minimum" else pair
            xml = root / "reports" / (name + ".xml")
            body = "".join('<testcase classname="' + owner + '" name="' + case + '"/>'
                           for owner, case in selected["selected"])
            xml.write_text('<testsuites><testsuite tests="' + str(len(selected["selected"])) + '">'
                           + body + '</testsuite></testsuites>')
            log = root / "logs" / (name + ".stderr")
            log.write_text(str(len(selected["selected"])) + " passed, "
                           + str(selected["reported_test_skip_count"]) + " skipped\n")
            rows.append({"name": name, "result": support.admit_junit(xml, log, selected)})
            planned[name] = {"package": support.PACKAGE, "mode": "default", "layer": layer}
        binary.unlink()
        summary = {"plan": {"consumer_modes": ["default"], "junit": planned, "reports": {}},
                   "stages": rows}
        matrix.check_evidence(self.repo, root, summary)
        full["selected"] = []
        with self.assertRaises(ValueError):
            matrix.check_evidence(self.repo, root, summary)


    def test_nested_runtime_probe_remains_required_after_artifact_transport(self):
        self.data["owners"].append({"package": "codex-hepta-runtime", "modules": []})
        self.write_pair()
        self.assertEqual(self.admit()["status"], "passed")
        report = self.paths[0].parent / "runtime-fsync/probe.json"
        value = json.loads(report.read_text())
        value["checks"][3]["passed"] = False
        report.write_text(json.dumps(value))
        self.row("runtime-fsync-probe")["result"]["sha256"] = matrix.digest(report)
        with self.assertRaises(ValueError):
            self.admit()

    def test_cli_transport_keeps_two_roots_and_rejects_extra_missing_or_mixed_summary(self):
        self.save()
        support = self.paths[0].parent / "process-support"
        support.mkdir()
        (support / "receipt.json").write_text('{"scope":"physical process records"}')
        arguments = ["validation_matrix.py", "--repo", str(self.repo), "--reports", str(self.root),
                     "--expected-revision", self.source["revision"], "--job-result", "success"]
        with patch.object(sys, "argv", arguments), \
             patch.object(validate, "manifest", return_value=self.data), \
             patch("builtins.print") as printed:
            matrix.main()
            self.assertEqual(json.loads(printed.call_args.args[0])["status"], "passed")
            extra = support / "summary.json"
            extra.write_text(self.paths[0].read_text())
            with self.assertRaises(ValueError):
                matrix.main()
            extra.unlink()
            missing = self.paths[1].with_name("owner-receipt.json")
            self.paths[1].rename(missing)
            with self.assertRaises(ValueError):
                matrix.main()
            missing.rename(self.paths[1])
            self.summaries[1]["input_identity"]["source"]["revision"] = "d" * 40
            self.save()
            with self.assertRaises(ValueError):
                matrix.main()


if __name__ == "__main__":
    unittest.main()
