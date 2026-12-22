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
import target_provenance as provenance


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
                         "hia/native_source_preparation.py", "hia/native_elf_shared.selection.json"):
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

    def write_pair(self, native_elf_naming=False, native_archive=False, native_source_producer=False,
                   native_elf_shared=False, complete_consumers=False):
        self.summaries = []
        self.prepared_reports = []
        for mode, path in zip(matrix.MODES, self.paths):
            root = path.parent
            for name in ("logs", "reports"):
                (root / name).mkdir(parents=True, exist_ok=True)
            plan = matrix.plan(self.data, mode, True, native_archive=native_archive,
                               native_elf_naming=native_elf_naming,
                               native_source_preparation=native_source_producer, native_elf_shared=native_elf_shared,
                               complete_consumers=complete_consumers)
            rows = {name: {"name": name, "status": "passed", "result": {}} for name in plan["stages"]}
            # Routing and provenance fixture only, not a compiled build or resource witness.
            native_dir = root / "native"
            native_dir.mkdir(exist_ok=True)
            native_build = native_dir / "build.json"
            fixture_build = {
                "schema": "fixture-only", "build_mode": "fixture-only", "toolchain": {},
                "compiler_sha256": "e" * 64, "modules": {"fixture": {"codex_link_abi": {
                    "archive": "fixture.a", "archive_sha256": "d" * 64, "archive_bytes": 1}}}}
            if native_elf_shared:
                fixture_build.update(schema=matrix.shared.SCHEMA, status="built",
                                     shared_linking=matrix.shared.MODE)
            native_build.write_text(json.dumps(fixture_build))

            for name, key in plan["reports"].items():
                report = root / "reports" / (name + ".json")
                value = {"passed": True, "skipped": 0, key: 1}
                if name == "native-elf-shared-budget":
                    value.update(build_report_sha256=matrix.digest(root / "native/build.json"),
                                 selection_sha256=matrix.digest(self.repo / "hia/native_elf_shared.selection.json"))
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
            # Explicit orchestration-only provenance fixture; no Cargo product claim.
            source_files = provenance.source_files(self.repo)
            tools = {"rustc": "/fixture/rustc", "version": "rustc fixture",
                     "files": {"/fixture/rustc": {"bytes": 1, "sha256": "c" * 64}}}
            native_files = {str(native_build): provenance.file_record(native_build),
                            str(native_dir / "fixture.a"): {"bytes": 1, "sha256": "d" * 64}}
            native = {"root": str(native_dir), "files": native_files, "identity": provenance.native_identity(
                json.loads(native_build.read_text()), native_files, native_dir)} if mode == "native" else None
            target = str(root / "target")
            target_identity = {
                "source_root": str(self.repo), "source": self.source, "mode": mode,
                "source_files_sha256": matrix.canonical_digest(source_files),
                "tools_sha256": matrix.canonical_digest(tools),
                "configuration_sha256": matrix.canonical_digest({}),
                "runtime_configuration_sha256": matrix.canonical_digest({"wrappers": {}, "policy": None}),
                "native": native["identity"] if native else None}
            record = {"schema": provenance.SCHEMA, "status": "passed", "inputs_unchanged": True,
                      "mode": mode, "target": target, "products": {"files": {}, "hia_build_scripts": {}},
                       "inputs": {"identity": target_identity, "tools": tools, "configuration": {},
                                 "runtime_configuration": {"files": {}, "identity": {"wrappers": {}, "policy": None}},
                                 "native": native, "source": {"root": str(self.repo), "git": self.source,
                                 "files": source_files, "files_sha256": matrix.canonical_digest(source_files)}}}
            record["reused"] = False
            record["origin"] = {"observed_empty": True, "previous_products_sha256": None,
                "sha256": provenance.digest(provenance.canonical({
                    "schema": provenance.SCHEMA, "target": target, "identity": target_identity}) + b"\n")}
            target_report = root / "reports" / (mode + "-target-provenance.json")
            target_report.write_text(json.dumps(record))
            summary.update(source_root=str(self.repo), cargo_targets={mode: target})
            rows[mode + "-target-origin"]["result"] = {"identity": target_identity}
            rows[mode + "-target-provenance"]["result"] = provenance.replay(
                self.repo, target_report, self.source, mode, target, str(self.repo), rows["rustc"]["result"], native_build)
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
            if native_elf_shared:
                summary["native_elf_shared_selection"] = {
                    "path": str(self.repo / "hia/native_elf_shared.selection.json"),
                    "sha256": matrix.digest(self.repo / "hia/native_elf_shared.selection.json")}
            rows["plan-coverage"]["result"] = matrix.coverage(summary, plan)
            self.summaries.append(summary)
        self.save()

    def save(self):
        for path, summary in zip(self.paths, self.summaries):
            path.write_text(json.dumps(summary))

    def admit(self, paths=None, job_result="success", revision=None, native_elf_naming=False,
              native_archive=False, native_source_producer=False, native_elf_shared=False):
        self.save()
        with patch.object(validate, "manifest", return_value=self.data), \
             patch.object(preparation, "replay", side_effect=self.prepared_reports):
            return matrix.admit_pair(self.repo, paths if paths is not None else self.paths,
                                     revision or self.source["revision"], job_result,
                                     native_elf_naming=native_elf_naming, native_archive=native_archive,
                                     native_source_producer=native_source_producer,
                                     hepta_root=self.root / "compiler" if native_source_producer else None,
                                     native_elf_shared=native_elf_shared)

    def row(self, name, mode=0):
        return next(row for row in self.summaries[mode]["stages"] if row["name"] == name)

    def test_complete_pair_rechecks_real_reports(self):
        result = self.admit()
        self.assertEqual((result["status"], result["consumer_modes"], result["whole_product_qualified"]),
                         ("passed", ["default", "native"], False))

    def test_sync_receipt_is_required_by_plan_coverage_and_replay(self):
        self.data.update(platform_components=["fd_transfer", "fd_sync"], platform_count=2,
                         domain_abi_modules=["fd_transfer", "fd_sync"])
        self.write_pair()
        name = "fd-sync-build-receipt"
        for summary in self.summaries:
            self.assertIn(name, summary["plan"]["reports"])
            self.assertEqual(summary["plan"]["reports"][name], "checks")
            self.assertIn("fd_sync-abi", summary["plan"]["reports"])
            self.assertIn("fd-build-receipt", summary["plan"]["reports"])
        self.assertEqual(self.admit()["status"], "passed")
        original = copy.deepcopy(self.summaries)
        for mode in range(2):
            for corruption in ("missing", "shortened-plan", "zero-checks", "failed"):
                with self.subTest(mode=mode, corruption=corruption):
                    self.summaries = copy.deepcopy(original)
                    row = self.row(name, mode)
                    if corruption in ("missing", "shortened-plan"):
                        self.summaries[mode]["stages"].remove(row)
                        if corruption == "shortened-plan":
                            self.summaries[mode]["plan"]["stages"].remove(name)
                            del self.summaries[mode]["plan"]["reports"][name]
                    elif corruption == "zero-checks":
                        row["result"]["checks"] = 0
                    else:
                        row["status"] = "failed"
                    with self.assertRaises(ValueError):
                        self.admit()
            self.summaries = copy.deepcopy(original)
            report = self.paths[mode].parent / "reports" / (name + ".json")
            previous = report.read_bytes()
            report.write_text(json.dumps({"passed": True, "skipped": 0, "checks": 0}))
            with self.subTest(mode=mode, corruption="report-replay"), self.assertRaises(ValueError):
                self.admit()
            report.write_bytes(previous)

    def test_package_report_requires_the_current_full_plan_and_evidence_replay(self):
        self.data["owners"].append({"package": matrix.qualification.A.PACKAGE, "modules": []})
        self.write_pair(complete_consumers=True)
        with patch.object(validate, "manifest", return_value=self.data), \
             patch.object(matrix, "check_evidence") as replay:
            admitted = matrix.admit_package_report(self.repo, self.paths[1])
            self.assertGreater(admitted["owner_runs"], 0)
            replay.assert_called_once_with(self.repo, self.paths[1].parent, self.summaries[1])
        # The real plan/coverage checks must reject missing raw ABI or owner work,
        # even if both the top-level status and the remaining rows say passed.
        original = copy.deepcopy(self.summaries)
        self.row("hepta-source", 1)["result"]["revision"] = "0" * 40
        self.save()
        with patch.object(validate, "manifest", return_value=self.data), \
             self.assertRaisesRegex(ValueError, "compiler pin"):
            matrix.admit_package_report(self.repo, self.paths[1])
        for stage in ("responses_dispatch-abi", "native-codex-utils-string"):
            for shorten_plan in (False, True):
                self.summaries = copy.deepcopy(original)
                self.summaries[1]["stages"].remove(self.row(stage, 1))
                if shorten_plan:
                    self.summaries[1]["plan"]["stages"].remove(stage)
                self.save()
                with self.subTest(stage=stage, shorten_plan=shorten_plan), \
                     patch.object(validate, "manifest", return_value=self.data), \
                     self.assertRaisesRegex(ValueError, "plan changed|applicable stages"):
                    matrix.admit_package_report(self.repo, self.paths[1])
        self.write_pair()
        with self.assertRaisesRegex(ValueError, "complete current"):
            matrix.admit_package_report(self.repo, self.paths[1])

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

    def test_missing_cli_refresh_fails_native_owner_stage_coverage(self):
        self.data["owners"] = [{"package": package, "modules": []} for package in
                               (matrix.agentd.PACKAGE, "codex-hepta-infer-worker-host")]
        self.write_pair()
        for summary in self.summaries:
            matrix.coverage(summary, summary["plan"])
        native = self.summaries[1]
        for consumer in ("agentd", "worker"):
            broken = copy.deepcopy(native)
            stage = "native-" + consumer + "-codex-policy-defining-crate-refresh"
            broken["stages"] = [row for row in broken["stages"] if row["name"] != stage]
            with self.subTest(consumer=consumer), self.assertRaisesRegex(ValueError, "missing"):
                matrix.coverage(broken, native["plan"])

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

    def test_target_proof_replays_after_transport_with_updated_report_hash(self):
        for field in ("status", "source-root", "compiler", "configuration", "native-build"):
            self.write_pair()
            row = self.row("native-target-provenance", mode=1)
            report = self.paths[1].parent / "reports/native-target-provenance.json"
            value = json.loads(report.read_text())
            if field == "status":
                value["status"] = "active"
            elif field == "source-root":
                value["inputs"]["identity"]["source_root"] = "/another-checkout"
            elif field == "compiler":
                value["inputs"]["tools"]["version"] = "another compiler"
                value["inputs"]["identity"]["tools_sha256"] = matrix.canonical_digest(value["inputs"]["tools"])
            elif field == "configuration":
                value["inputs"]["configuration"]["unrecorded"] = True
            else:
                build = self.paths[1].parent / "native/build.json"
                data = json.loads(build.read_text())
                data["modules"]["fixture"]["codex_link_abi"]["archive_sha256"] = "f" * 64
                build.write_text(json.dumps(data))
                value["inputs"]["native"]["files"][str(build)] = provenance.file_record(build)
            report.write_text(json.dumps(value))
            row["result"]["sha256"] = matrix.digest(report)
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

    def test_complete_gate_adds_original_protocols_without_removing_current_owners(self):
        data = {"lock": {"modules": ["objective_timestamp"]}, "domain_abi_modules": [],
                "platform_components": [], "owners": [
                    {"package": package, "modules": []} for package in (
                        matrix.agentd.PACKAGE, matrix.exec_support.PACKAGE,
                        matrix.fixtures.artifact_fixture_policy.PACKAGE,
                        matrix.fixtures.memory_fixture_policy.PACKAGE,
                        "codex-hepta-infer-worker-host", "codex-hepta-learning-ledger")]}
        for mode in ("all", *matrix.MODES):
            with self.subTest(mode=mode):
                old = matrix.plan(data, mode, True)
                complete = matrix.plan(data, mode, True, complete_consumers=True)
                self.assertLessEqual(set(old["stages"]), set(complete["stages"]))
                self.assertLessEqual(set(old["junit"]), set(complete["junit"]))
                self.assertTrue(complete["complete_consumer_gate_enabled"])
                self.assertIn("current-source-native-and-retained-ELFs-final", complete["stages"])
                self.assertIn(matrix.transport.STAGE, complete["stages"])
                self.assertIn("objective-timestamp-receipt", complete["reports"])
                supports = [row["package"] for row in complete["junit"].values()
                            if row.get("complete_support")]
                self.assertNotIn("codex-hepta-learning-ledger", supports)
                if mode != "native":
                    self.assertIn(matrix.qualification.E.PACKAGE, supports)
                    self.assertIn(matrix.qualification.I.PACKAGE, supports)
                for selected in matrix.consumer_modes(mode):
                    prefix = selected + "-" + matrix.agentd.PACKAGE
                    self.assertIn(prefix + "-original-and-required-identities", complete["stages"])
                    for profile in matrix.agentd.PROFILES:
                        self.assertIn(prefix + "-" + profile + "-compiled-custody", complete["stages"])
                    self.assertIn(selected + "-" + matrix.exec_support.PACKAGE + "-compiled-custody",
                                  complete["stages"])
        summaries = copy.deepcopy(self.summaries)
        with patch.object(validate, "manifest", return_value=data), self.assertRaises(ValueError):
            matrix.admit_pair(self.repo, self.paths, self.source["revision"], "success",
                              complete_consumers=True)
        self.assertEqual(self.summaries, summaries)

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
        original_admit = matrix.admit_pair
        def orchestration_fixture(*args, **kwargs):
            # The CLI must request the complete gate. This existing
            # tiny fixture tests transport routing, not Rust custody.
            self.assertIs(kwargs.pop("complete_consumers"), True)
            return original_admit(*args, **kwargs)
        with patch.object(matrix, "admit_pair", side_effect=orchestration_fixture), \
             patch.object(sys, "argv", arguments), \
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
        self.assertIn("--native-elf-shared source/hia/native_elf_shared.selection.json", source)
        aggregate = source.split("  native:\n", 1)[1]
        self.assertIn("--native-source-producer", aggregate)
        self.assertIn("--native-archive", aggregate)
        self.assertIn("--native-elf-naming", aggregate)
        self.assertIn("--native-elf-shared", aggregate)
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


    def test_shared_plan_and_selection_remain_independent_of_all_three_backends(self):
        for producer in (False, True):
            for archive in (False, True):
                for naming in (False, True):
                    options = dict(native_source_producer=producer, native_archive=archive,
                                   native_elf_naming=naming, native_elf_shared=True)
                    with self.subTest(options=options):
                        self.write_pair(**options)
                        self.assertTrue(self.admit(**options)["native_elf_shared"])
        for mode in ("all", *matrix.MODES):
            before = matrix.plan(self.data, mode, True)
            after = matrix.plan(self.data, mode, True, native_elf_shared=True)
            self.assertEqual(set(after["stages"]) - set(before["stages"]),
                             {"native-elf-shared-budget"})
            self.assertEqual(after["reports"]["native-elf-shared-budget"], "native_calls")

    def test_shared_pair_rejects_selection_build_budget_and_status_mismatches(self):
        for mutation in ("missing-stage", "zero-calls", "missing-selection", "changed-selection",
                         "legacy-build", "wrong-build-hash", "wrong-budget-selection", "cancelled"):
            self.write_pair(native_elf_shared=True)
            if mutation == "missing-stage":
                self.summaries[0]["stages"].remove(self.row("native-elf-shared-budget"))
            elif mutation == "zero-calls":
                self.row("native-elf-shared-budget")["result"]["native_calls"] = 0
            elif mutation == "missing-selection":
                del self.summaries[0]["native_elf_shared_selection"]
            elif mutation == "changed-selection":
                self.summaries[0]["native_elf_shared_selection"]["sha256"] = "0" * 64
            elif mutation == "cancelled":
                self.row("native-elf-shared-budget")["status"] = "cancelled"
            elif mutation == "legacy-build":
                (self.paths[0].parent / "native/build.json").write_text(json.dumps({
                    "schema": "codex.hia.native-build.v5", "status": "built",
                    "shared_linking": matrix.shared.LEGACY}))
            else:
                report = self.paths[0].parent / "reports/native-elf-shared-budget.json"
                value = json.loads(report.read_text())
                value["build_report_sha256" if mutation == "wrong-build-hash" else "selection_sha256"] = "0" * 64
                report.write_text(json.dumps(value))
                self.row("native-elf-shared-budget")["result"]["sha256"] = matrix.digest(report)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.admit(native_elf_shared=True)
        self.write_pair(native_elf_shared=True)
        with self.assertRaises(ValueError):
            self.admit()
        self.write_pair()
        self.summaries[0]["native_elf_shared_selection"] = {
            "path": "/unused/selection.json", "sha256": "a" * 64}
        with self.assertRaises(ValueError):
            self.admit()

    def test_shared_validation_routes_actual_builder_option_and_common_budget(self):
        for mode in ("all", *matrix.MODES):
            output = self.root / ("shared-route-" + mode)
            output.mkdir()
            commands = {}
            def stage(run, name, command=None, **options):
                commands[name] = command
                result = {"temporary-directory": {"path": str(self.root)}, "manifest": self.data,
                          "rustc": {"path": sys.executable},
                          "nextest-configuration": {"sha256": "fixture"}}.get(name, {})
                item = {"name": name, "status": "passed", "result": result}
                run.summary["stages"].append(item)
                return item
            selection = self.repo / "hia/native_elf_shared.selection.json"
            with patch.object(validate.Run, "stage", stage), \
                 patch.object(validate, "prepare_runtime_support", return_value=None), \
                 patch.object(validate, "owner_tests"):
                self.assertEqual(validate.validate(self.repo, output, self.root / "compiler", None,
                                 consumer_mode=mode, native_elf_shared=selection), 0)
            builder = commands["native-build"]
            self.assertEqual(builder[builder.index("--native-elf-shared") + 1], selection)
            self.assertNotIn("--native-elf-naming", builder)
            self.assertNotIn("--native-archive", builder)
            self.assertNotIn("--native-source-producer", builder)
            self.assertIn("native-elf-shared-budget", commands)
            summary = json.loads((output / "summary.json").read_text())
            self.assertEqual(summary["plan"]["reports"]["native-elf-shared-budget"], "native_calls")
            self.assertEqual(summary["native_elf_shared_selection"]["sha256"], matrix.digest(selection))

class NduSharedReferencePlanTests(unittest.TestCase):
    def test_shared_reference_is_planned_once_for_either_or_both_modules(self):
        base = {"lock": {}, "domain_abi_modules": [], "platform_components": [], "owners": []}
        original = matrix.plan(base, "default", True)
        for modules in (["ndu_aggregation"], ["ndu_preference"], ["ndu_aggregation", "ndu_preference"]):
            data = {**base, "domain_abi_modules": modules}
            plan = matrix.plan(data, "default", True)
            expected = {"ndu-original-candidate", "ndu-original-dependencies", "ndu-original-reference"}
            expected.update(name + "-abi" for name in modules)
            self.assertEqual(set(plan["stages"]) - set(original["stages"]), expected)
            self.assertEqual(len(plan["stages"]), len(set(plan["stages"])))
            self.assertEqual(plan["reports"]["ndu-original-dependencies"], "checks")
            self.assertEqual(plan["reports"]["ndu-original-reference"], "checks")

    def test_shared_plan_rejects_missing_reference_or_deadline_evidence(self):
        data = {"lock": {}, "domain_abi_modules": ["ndu_aggregation", "ndu_preference"],
                "platform_components": [], "owners": []}
        plan = matrix.plan(data, "default", True)
        # Orchestration-only data: this cannot pass the independent evidence reader.
        rows = {name: {"name": name, "status": "passed", "result": {}} for name in plan["stages"]}
        for name, key in plan["reports"].items():
            rows[name]["result"] = {key: 1}
        rows["inputs-unchanged"]["result"] = {"unchanged": True}
        for name, deadline in (("ndu-original-dependencies", 130), ("ndu-original-reference", 610),
                               ("ndu_aggregation-abi", 60), ("ndu_preference-abi", 60)):
            rows[name].update(wall_seconds=deadline, timeout=False, outer_group_absent=True,
                              outer_group_kill_attempts=0, outer_reap_attempts=0,
                              primary_error=None, cleanup_error=None, reap_error=None)
        summary = {"plan": plan, "stages": list(rows.values())}
        self.assertEqual(matrix.coverage(summary, plan)["stages"], len(plan["stages"]))
        for name in ("ndu-original-candidate", "ndu-original-dependencies", "ndu-original-reference"):
            changed = copy.deepcopy(summary)
            changed["stages"] = [row for row in changed["stages"] if row["name"] != name]
            with self.assertRaises(ValueError):
                matrix.coverage(changed, plan)
        for field, value in (("wall_seconds", 611), ("timeout", True), ("outer_group_absent", False),
                             ("outer_group_kill_attempts", 1), ("outer_reap_attempts", False),
                             ("primary_error", "failure"), ("reap_error", "failure")):
            changed = copy.deepcopy(summary)
            row = next(item for item in changed["stages"] if item["name"] == "ndu-original-reference")
            row[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                matrix.coverage(changed, plan)


class ResumeGuardPlanControls(unittest.TestCase):
    def test_original_matrix_requires_guard_only_after_complete_default_exec(self):
        data = {"lock": {"revision": "a" * 40}, "domain_abi_modules": [],
                "platform_components": [], "platform_count": 0, "link_owners": [],
                "owners": [{"package": "codex-exec-server", "modules": []},
                           {"package": matrix.fixtures.artifact_fixture_policy.PACKAGE, "modules": []}]}
        name = matrix.exec_support.resume_guard.STAGE
        for mode in ("default", "native", "all"):
            for complete in (False, True):
                with self.subTest(mode=mode, complete=complete):
                    plan = matrix.plan(data, mode, True, complete_consumers=complete)
                    self.assertEqual(name in plan["stages"], complete and mode != "native")
                    for selected in matrix.consumer_modes(mode):
                        prefix = selected + "-codex-exec-server"
                        self.assertIn(prefix, plan["junit"])
                        self.assertIn(prefix + "-current-smoke", plan["junit"])
                        self.assertIn(prefix + "-latest", plan["junit"])


if __name__ == "__main__":
    unittest.main()
