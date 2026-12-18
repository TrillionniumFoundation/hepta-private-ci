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
import native_source_preparation as preparation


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
                         "hia/native_elf_naming.selection.json", "hia/native_archive.selection.json",
                         "hia/native_source_preparation.py"):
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

    def write_pair(self, native_elf_naming=False, native_archive=False, native_source_producer=False):
        self.summaries = []
        self.prepared_reports = []
        for mode, path in zip(matrix.MODES, self.paths):
            root = path.parent
            for name in ("logs", "reports"):
                (root / name).mkdir(parents=True, exist_ok=True)
            plan = matrix.plan(self.data, mode, True, native_archive=native_archive,
                               native_elf_naming=native_elf_naming,
                               native_source_preparation=native_source_producer)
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
            if native_archive:
                summary["native_archive_selection"] = {
                    "path": str(self.repo / "hia/native_archive.selection.json"),
                    "sha256": matrix.digest(self.repo / "hia/native_archive.selection.json")}
            if native_source_producer:
                # Orchestration fixture only: replay is mocked below, never claimed as cold execution.
                prepared = root / "reports/native-source-preparation"
                prepared.mkdir(exist_ok=True)
                original = "/independent-runner-" + mode + "/prepared"
                (prepared / "preparation.json").write_text(json.dumps({"root": original}))
                (root / "native").mkdir(exist_ok=True)
                (root / "native/build.json").write_text("unit component build fixture\n")
                observed = {"status": "passed", "checks": 13,
                    "selection_sha256": ("d" if mode == "default" else "e") * 64,
                    "producing_build_sha256": matrix.digest(root / "native/build.json"),
                    "identity": {"pin": copy.deepcopy(rows["hepta-source"]["result"]),
                                 "producer_sha256": "f" * 64}}
                report = root / "reports/native-source-preparation.json"
                report.write_text(json.dumps(observed))
                rows["native-source-preparation"]["result"] = validate.positive_report(report, "checks")
                summary["native_source_selection"] = {
                    "path": original + "/selection.json", "sha256": observed["selection_sha256"]}
                self.prepared_reports.append(observed)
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

    def admit(self, paths=None, job_result="success", revision=None, native_elf_naming=False,
              native_archive=False, native_source_producer=False):
        self.save()
        with patch.object(validate, "manifest", return_value=self.data), \
             patch.object(preparation, "replay", side_effect=self.prepared_reports):
            return matrix.admit_pair(self.repo, paths if paths is not None else self.paths,
                                     revision or self.source["revision"], job_result,
                                     native_elf_naming=native_elf_naming, native_archive=native_archive,
                                     native_source_producer=native_source_producer,
                                     hepta_root=self.root / "compiler" if native_source_producer else None)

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


    def test_selected_archive_pair_requires_budget_and_exact_selection(self):
        self.write_pair(native_archive=True)
        self.assertEqual(self.admit(native_archive=True)["status"], "passed")
        with self.assertRaises(ValueError):
            self.admit()
        for mutation in ("missing-budget", "zero-budget", "missing-selection", "changed-selection"):
            self.write_pair(native_archive=True)
            if mutation == "missing-budget":
                self.summaries[0]["stages"].remove(self.row("native-archive-budget"))
            elif mutation == "zero-budget":
                self.row("native-archive-budget")["result"]["checks"] = 0
            elif mutation == "missing-selection":
                del self.summaries[0]["native_archive_selection"]
            else:
                self.summaries[0]["native_archive_selection"]["sha256"] = "0" * 64
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.admit(native_archive=True)

    def test_all_three_backends_allow_distinct_runner_paths_with_identical_producer_identity(self):
        self.write_pair(native_archive=True, native_elf_naming=True, native_source_producer=True)
        observed = self.admit(native_archive=True, native_elf_naming=True, native_source_producer=True)
        self.assertEqual(observed["native_source_identity"], self.prepared_reports[0]["identity"])
        self.assertNotEqual(self.summaries[0]["native_source_selection"],
                            self.summaries[1]["native_source_selection"])
        for mode in ("all", *matrix.MODES):
            before = matrix.plan(self.data, mode, True, True, True)
            after = matrix.plan(self.data, mode, True, True, True, True)
            self.assertEqual(set(after["stages"]) - set(before["stages"]),
                             {"native-source-preparation"})
            self.assertEqual(after["reports"]["native-source-preparation"], "checks")

    def test_prepared_source_pair_refuses_missing_changed_or_different_evidence(self):
        for mutation in ("missing-stage", "zero-checks", "missing-selection", "selection-hash",
                         "selection-path", "producing-build", "producer-identity", "compiler-tree"):
            self.write_pair(native_archive=True, native_elf_naming=True, native_source_producer=True)
            if mutation == "missing-stage":
                self.summaries[0]["stages"].remove(self.row("native-source-preparation"))
            elif mutation == "zero-checks":
                self.row("native-source-preparation")["result"]["checks"] = 0
            elif mutation == "missing-selection":
                del self.summaries[0]["native_source_selection"]
            elif mutation == "selection-hash":
                self.summaries[0]["native_source_selection"]["sha256"] = "0" * 64
            elif mutation == "selection-path":
                self.summaries[0]["native_source_selection"]["path"] = "/unrelated/selection.json"
            elif mutation == "producing-build":
                (self.paths[0].parent / "native/build.json").write_text("different build\n")
            elif mutation == "producer-identity":
                self.prepared_reports[1]["identity"]["producer_sha256"] = "0" * 64
            else:
                self.row("hepta-source")["result"]["tree"] = "0" * 40
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.admit(native_archive=True, native_elf_naming=True, native_source_producer=True)
        self.write_pair(native_source_producer=True)
        with patch.object(validate, "manifest", return_value=self.data), self.assertRaises(ValueError):
            matrix.admit_pair(self.repo, self.paths, self.source["revision"], "success",
                              native_source_producer=True)

    def test_unselected_source_claim_is_not_admitted(self):
        self.summaries[0]["native_source_selection"] = {"path": "/unused.json", "sha256": "a" * 64}
        with self.assertRaises(ValueError):
            self.admit()

    def test_workflow_prepares_each_runner_and_supersedes_only_its_existing_group(self):
        source = (REPO / ".github/workflows/hia-native.yml").read_text()
        self.assertIn('group: "${{ github.workflow }}::${{ github.event.pull_request.head.ref || github.ref_name }}"', source)
        self.assertIn("cancel-in-progress: true", source)
        self.assertNotIn("cancel-in-progress: false", source)
        self.assertIn('consumer_mode: [default, native]', source)
        self.assertIn("python3 -B source/hia/native_source_preparation.py", source)
        self.assertIn("source/hia/validate.py", source)
        self.assertIn('--native-source-preparation "${{ runner.temp }}/hia-source-producer-', source)
        self.assertIn("--native-archive source/hia/native_archive.selection.json", source)
        self.assertIn("--native-elf-naming source/hia/native_elf_naming.selection.json", source)
        aggregate = source.split("  native:\n", 1)[1]
        self.assertIn("--native-source-producer", aggregate)
        self.assertIn("--native-archive", aggregate)
        self.assertIn("--native-elf-naming", aggregate)
        self.assertIn('--job-result "$MATRIX_RESULT"', aggregate)
        self.assertIn('MATRIX_RESULT: "${{ needs.consumers.result }}"', aggregate)
        self.assertNotIn("/home/alex/", source)

    def test_failed_preparation_blocks_original_abi_and_both_owner_modes(self):
        prepared = self.root / "prepared-failure"
        prepared.mkdir()
        selection = prepared / "selection.json"
        selection.write_text("{}\n")
        output = self.root / "preparation-rejected"
        output.mkdir()
        real_stage = validate.Run.stage
        def stage(run, name, command=None, **options):
            if name == "native-source-preparation" or any(
                    row["status"] != "passed" for row in options.get("depends", ())):
                return real_stage(run, name, command, **options)
            result = {"temporary-directory": {"path": str(self.root)}, "manifest": self.data,
                      "rustc": {"path": sys.executable},
                      "nextest-configuration": {"sha256": "fixture"}}.get(name, {})
            item = {"name": name, "status": "passed", "result": result}
            run.summary["stages"].append(item)
            return item
        def owners(run, repo, selected, native, config, environment, dependencies, support):
            for owner in selected:
                real_stage(run, ("native-" if native else "default-") + owner["package"],
                           [sys.executable, "-c", "raise AssertionError('must remain blocked')"],
                           depends=dependencies)
        with patch.object(validate.Run, "stage", stage), \
             patch.object(validate.source_preparation, "capture", side_effect=ValueError("prepared bytes rejected")), \
             patch.object(validate, "prepare_runtime_support", return_value=None), \
             patch.object(validate, "owner_tests", owners):
            self.assertEqual(validate.validate(self.repo, output, self.root / "compiler", None,
                             native_source_producer=selection, native_source_preparation=prepared), 1)
        summary = json.loads((output / "summary.json").read_text())
        rows = {row["name"]: row for row in summary["stages"]}
        self.assertEqual(rows["native-source-preparation"]["status"], "failed")
        for name in ("build-receipt", "responses_dispatch-abi", "default-codex-utils-string",
                     "native-codex-utils-string", "policy-prepare"):
            with self.subTest(stage=name):
                self.assertEqual(rows[name]["status"], "blocked")
                self.assertIn("native-source-preparation", rows[name]["dependencies"])

if __name__ == "__main__":
    unittest.main()
