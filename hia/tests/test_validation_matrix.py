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
                         "hia/native_source_preparation.py", "hia/native_elf_shared.selection.json",
                         "hia/native_source_layout.selection.json"):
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

    def test_fd_sync_receipt_selection_preserves_all_mode_plans(self):
        original = copy.deepcopy(self.data)
        original["owners"] = [{"package": "codex-hepta-learning-artifacts",
                               "modules": ["unified_diff"]}]
        original["platform_components"] = ["fd_transfer"]
        selected = copy.deepcopy(original)
        selected["platform_components"].append("fd_sync")
        for mode in ("all", "default", "native"):
            for complete in (False, True):
                with self.subTest(mode=mode, complete=complete):
                    before = matrix.plan(original, mode, True, complete_consumers=complete)
                    after = matrix.plan(selected, mode, True, complete_consumers=complete)
                    before["reports"]["fd-sync-build-receipt"] = "checks"
                    before["stages"] = sorted([*before["stages"], "fd-sync-build-receipt"])
                    self.assertEqual(before, after)

    def test_selected_fd_sync_receipt_cannot_be_omitted_or_forged(self):
        self.data["platform_components"] = ["fd_transfer", "fd_sync"]
        self.write_pair()
        for summary in self.summaries:
            expected = summary["plan"]
            matrix.coverage(summary, expected)
            for mutation in ("missing", "duplicate", "failed", "exit", "empty"):
                with self.subTest(mode=summary["consumer_mode"], mutation=mutation):
                    changed = copy.deepcopy(summary)
                    row = next(item for item in changed["stages"]
                               if item["name"] == "fd-sync-build-receipt")
                    if mutation == "missing":
                        changed["stages"].remove(row)
                    elif mutation == "duplicate":
                        changed["stages"].append(copy.deepcopy(row))
                    elif mutation == "failed":
                        row["status"] = "failed"
                    elif mutation == "exit":
                        row["returncode"] = 7
                    else:
                        row["result"]["checks"] = 0
                    with self.assertRaises(ValueError):
                        matrix.coverage(changed, expected)

    def write_pair(self, native_elf_naming=False, native_archive=False, native_source_producer=False,
                   native_elf_shared=False, complete_consumers=False, native_source_layout=False):
        self.summaries = []
        self.prepared_reports = []
        for mode, path in zip(matrix.MODES, self.paths):
            root = path.parent
            for name in ("logs", "reports"):
                (root / name).mkdir(parents=True, exist_ok=True)
            plan = matrix.plan(self.data, mode, True, native_archive=native_archive,
                               native_elf_naming=native_elf_naming,
                               native_source_preparation=native_source_producer, native_elf_shared=native_elf_shared,
                               complete_consumers=complete_consumers, native_source_layout=native_source_layout)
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

    def test_unselected_link_receipt_needs_no_fixture_admission_module(self):
        self.assertFalse((self.repo / "hia/tests/native_link_receipt_admission.py").exists())
        for path, summary in zip(self.paths, self.summaries):
            with self.subTest(mode=summary["consumer_mode"]):
                self.assertIsNone(matrix.admit_link_receipt(self.repo, path.parent, summary, False))

    def test_unselected_link_receipt_rejects_selection_and_all_receipt_fields(self):
        for path, summary in zip(self.paths, self.summaries):
            mode = summary["consumer_mode"]
            build_path = path.parent / "native/build.json"
            original = build_path.read_bytes()
            for claim in (None, False, {}, {"path": "/fixture/selection.json", "sha256": "0" * 64}):
                with self.subTest(mode=mode, claim=claim), self.assertRaisesRegex(
                        ValueError, "unselected matrix claims native receipts"):
                    matrix.admit_link_receipt(self.repo, path.parent,
                        {**summary, "native_link_receipt_selection": claim}, False)
            for key in ("link_receipt_backend", "link_receipt_source_sha256",
                        "link_receipt_unknown", "link_receipt_"):
                build = json.loads(original)
                build[key] = False
                try:
                    build_path.write_text(json.dumps(build))
                    with self.subTest(mode=mode, key=key), self.assertRaisesRegex(
                            ValueError, "unselected build claims native link receipts"):
                        matrix.admit_link_receipt(self.repo, path.parent, summary, False)
                finally:
                    build_path.write_bytes(original)
            self.assertEqual(build_path.read_bytes(), original)

    def test_unselected_fd_link_receipt_needs_no_fixture_admission_module(self):
        self.assertFalse((self.repo / "hia/tests/native_fd_link_receipt_admission.py").exists())
        for path, summary in zip(self.paths, self.summaries):
            with self.subTest(mode=summary["consumer_mode"]):
                self.assertIsNone(matrix.admit_fd_link_receipt(self.repo, path.parent, summary, False))

    def test_unselected_fd_link_receipt_rejects_selection_and_all_receipt_fields(self):
        for path, summary in zip(self.paths, self.summaries):
            mode = summary["consumer_mode"]
            build_path = path.parent / "native/build.json"
            original = build_path.read_bytes()
            for claim in (None, False, {}, {"path": "/fixture/selection.json", "sha256": "0" * 64}):
                with self.subTest(mode=mode, claim=claim), self.assertRaisesRegex(
                        ValueError, "unselected matrix claims native receipts"):
                    matrix.admit_fd_link_receipt(self.repo, path.parent,
                        {**summary, "native_fd_link_receipt_selection": claim}, False)
            for key in ("fd_link_receipt_backend", "fd_link_receipt_source_sha256",
                        "fd_link_receipt_unknown", "fd_link_receipt_"):
                build = json.loads(original)
                build[key] = False
                try:
                    build_path.write_text(json.dumps(build))
                    with self.subTest(mode=mode, key=key), self.assertRaisesRegex(
                            ValueError, "unselected build claims native link receipts"):
                        matrix.admit_fd_link_receipt(self.repo, path.parent, summary, False)
                finally:
                    build_path.write_bytes(original)
            self.assertEqual(build_path.read_bytes(), original)

    def test_agent_run_drain_is_required_only_with_its_selected_module(self):
        self.data["owners"].append({"package": matrix.qualification.A.PACKAGE, "modules": []})
        selected = {**self.data, "domain_abi_modules": ["agent_run_start_cancel"]}
        gates = {"agent_run_start_cancel-abi": "native_calls", "agent-run-drain-abi": "native_calls",
                 "agent-run-indeterminate-abi": "native_calls"}
        for mode in ("all", *matrix.MODES):
            for complete in (False, True):
                with self.subTest(mode=mode, complete=complete):
                    before = matrix.plan(self.data, mode, True, complete_consumers=complete)
                    after = matrix.plan(selected, mode, True, complete_consumers=complete)
                    self.assertEqual(after, {**before,
                        "stages": sorted([*before["stages"], *gates]),
                        "reports": {**before["reports"], **gates}})

    def test_agent_run_drain_pair_rejects_missing_duplicate_or_uncounted_gate(self):
        self.data["domain_abi_modules"] = ["agent_run_start_cancel"]
        self.write_pair()
        gate = "agent-run-drain-abi"
        self.assertIn(gate, self.summaries[0]["plan"]["stages"])
        self.assertEqual(self.admit()["status"], "passed")
        original = copy.deepcopy(self.summaries)
        for mutation in ("missing", "duplicate", "renamed", "zero", "boolean", "wrong-counter", "old-plan"):
            self.summaries = copy.deepcopy(original)
            row = self.row(gate)
            if mutation == "missing":
                self.summaries[0]["stages"].remove(row)
            elif mutation == "duplicate":
                self.summaries[0]["stages"].append(copy.deepcopy(row))
            elif mutation == "renamed":
                row["name"] = "agent_run_drain-abi"
            elif mutation == "wrong-counter":
                row["result"]["checks"] = row["result"].pop("native_calls")
            elif mutation == "old-plan":
                self.summaries[0]["stages"].remove(row)
                self.summaries[0]["plan"]["stages"].remove(gate)
                del self.summaries[0]["plan"]["reports"][gate]
            else:
                row["result"]["native_calls"] = 0 if mutation == "zero" else True
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.admit()

    def test_agent_run_indeterminate_pair_rejects_missing_duplicate_or_uncounted_gate(self):
        self.data["domain_abi_modules"] = ["agent_run_start_cancel"]
        self.write_pair()
        gate = "agent-run-indeterminate-abi"
        self.assertIn(gate, self.summaries[0]["plan"]["stages"])
        self.assertEqual(self.admit()["status"], "passed")
        original = copy.deepcopy(self.summaries)
        for mutation in ("missing", "duplicate", "renamed", "zero", "boolean", "wrong-counter", "old-plan"):
            self.summaries = copy.deepcopy(original)
            row = self.row(gate)
            if mutation == "missing":
                self.summaries[0]["stages"].remove(row)
            elif mutation == "duplicate":
                self.summaries[0]["stages"].append(copy.deepcopy(row))
            elif mutation == "renamed":
                row["name"] = "agent_run_indeterminate-abi"
            elif mutation == "wrong-counter":
                row["result"]["checks"] = row["result"].pop("native_calls")
            elif mutation == "old-plan":
                self.summaries[0]["stages"].remove(row)
                self.summaries[0]["plan"]["stages"].remove(gate)
                del self.summaries[0]["plan"]["reports"][gate]
            else:
                row["result"]["native_calls"] = 0 if mutation == "zero" else True
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.admit()

    def test_agent_run_drain_routes_current_profile_and_compiler_with_its_original_gate(self):
        self.data["domain_abi_modules"] = ["agent_run_start_cancel"]
        gates = {"agent_run_start_cancel-abi": "test_agent_run_start_cancel_abi.py",
                 "agent-run-drain-abi": "test_agent_run_drain_abi.py",
                 "agent-run-indeterminate-abi": "test_agent_run_indeterminate_abi.py"}
        scripts = self.repo / "hia/tests"
        scripts.mkdir()
        # Execute only the argument/report fixtures, never claim a native ABI run.
        for script in gates.values():
            (scripts / script).write_text(
                "import argparse, json\nfrom pathlib import Path\n"
                "parser = argparse.ArgumentParser()\n"
                "parser.add_argument('--library-dir', required=True)\n"
                "parser.add_argument('--build-profile', choices=['current-locked'], required=True)\n"
                "parser.add_argument('--rustc', required=True)\n"
                "parser.add_argument('--report', type=Path, required=True)\n"
                "args = parser.parse_args()\n"
                "args.report.with_suffix('.capture.json').write_text(json.dumps(dict(\n"
                "    script=Path(__file__).name, library_dir=args.library_dir,\n"
                "    build_profile=args.build_profile, rustc=args.rustc)))\n"
                "args.report.write_text(json.dumps(dict(passed=True, skipped=0, native_calls=1)))\n")
        compiler = self.root / "selected-rustc"
        real_stage = validate.Run.stage
        for mode in ("all", *matrix.MODES):
            for failed in (None, "native-build", "rustc"):
                with self.subTest(mode=mode, failed=failed):
                    output = self.root / f"drain-route-{mode}-{failed}"
                    output.mkdir()
                    dependencies = {}

                    def stage(run, name, command=None, **options):
                        if name in gates:
                            dependencies[name] = [row["name"] for row in options["depends"]]
                            return real_stage(run, name, command, **options)
                        result = {"temporary-directory": {"path": str(self.root)}, "manifest": self.data,
                                  "rustc": {"path": str(compiler)},
                                  "nextest-configuration": {"sha256": "fixture"}}.get(name, {})
                        item = {"name": name, "status": "failed" if name == failed else "passed",
                                "result": result}
                        run.summary["stages"].append(item)
                        return item

                    with patch.object(validate.Run, "stage", stage), \
                         patch.object(validate, "prepare_runtime_support", return_value=None), \
                         patch.object(validate, "owner_tests"):
                        returned = validate.validate(self.repo, output, self.root / "compiler", None,
                                                     consumer_mode=mode)
                    self.assertEqual(returned, 0 if failed is None else 1)
                    summary = json.loads((output / "summary.json").read_text())
                    for gate, script in gates.items():
                        self.assertEqual(dependencies[gate], ["native-build", "rustc"])
                        self.assertEqual(summary["plan"]["stages"].count(gate), 1)
                        self.assertEqual(summary["plan"]["reports"][gate], "native_calls")
                        rows = [row for row in summary["stages"] if row["name"] == gate]
                        self.assertEqual(len(rows), 1)
                        capture = output / "reports" / (gate + ".capture.json")
                        if failed is None:
                            self.assertEqual((rows[0]["status"], rows[0]["result"]["native_calls"]), ("passed", 1))
                            self.assertEqual(json.loads(capture.read_text()), {
                                "script": script, "library_dir": str(output / "native"),
                                "build_profile": "current-locked", "rustc": str(compiler)})
                        else:
                            self.assertEqual((rows[0]["status"], rows[0]["dependencies"]), ("blocked", [failed]))
                            self.assertFalse(capture.exists())

    def test_agent_run_removal_is_required_only_with_its_selected_module(self):
        self.data["owners"].append({"package": matrix.qualification.A.PACKAGE, "modules": []})
        selected = {**self.data, "domain_abi_modules": ["agent_run_transition"]}
        gates = {"agent_run_transition-abi": "native_calls", "agent-run-remove-closed-abi": "native_calls"}
        for mode in ("all", *matrix.MODES):
            for complete in (False, True):
                with self.subTest(mode=mode, complete=complete):
                    before = matrix.plan(self.data, mode, True, complete_consumers=complete)
                    after = matrix.plan(selected, mode, True, complete_consumers=complete)
                    self.assertEqual(after, {**before,
                        "stages": sorted([*before["stages"], *gates]),
                        "reports": {**before["reports"], **gates}})

    def test_agent_run_removal_pair_rejects_missing_duplicate_or_uncounted_gate(self):
        self.data["domain_abi_modules"] = ["agent_run_transition"]
        self.write_pair()
        gate = "agent-run-remove-closed-abi"
        self.assertIn(gate, self.summaries[0]["plan"]["stages"])
        self.assertEqual(self.admit()["status"], "passed")
        original = copy.deepcopy(self.summaries)
        for mutation in ("missing", "duplicate", "renamed", "zero", "boolean", "wrong-counter", "old-plan"):
            self.summaries = copy.deepcopy(original)
            row = self.row(gate)
            if mutation == "missing":
                self.summaries[0]["stages"].remove(row)
            elif mutation == "duplicate":
                self.summaries[0]["stages"].append(copy.deepcopy(row))
            elif mutation == "renamed":
                row["name"] = "agent_run_remove_closed-abi"
            elif mutation == "wrong-counter":
                row["result"]["checks"] = row["result"].pop("native_calls")
            elif mutation == "old-plan":
                self.summaries[0]["stages"].remove(row)
                self.summaries[0]["plan"]["stages"].remove(gate)
                del self.summaries[0]["plan"]["reports"][gate]
            else:
                row["result"]["native_calls"] = 0 if mutation == "zero" else True
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.admit()

    def test_agent_run_removal_routes_current_profile_and_compiler_with_transition(self):
        self.data["domain_abi_modules"] = ["agent_run_transition"]
        gates = {"agent_run_transition-abi": "test_agent_run_transition_abi.py",
                 "agent-run-remove-closed-abi": "test_agent_run_remove_closed_abi.py"}
        scripts = self.repo / "hia/tests"
        scripts.mkdir()
        # Execute only the argument/report fixtures, never claim a native ABI run.
        for script in gates.values():
            (scripts / script).write_text(
                "import argparse, json\nfrom pathlib import Path\n"
                "parser = argparse.ArgumentParser()\n"
                "parser.add_argument('--library-dir', required=True)\n"
                "parser.add_argument('--build-profile', choices=['current-locked'], required=True)\n"
                "parser.add_argument('--rustc', required=True)\n"
                "parser.add_argument('--report', type=Path, required=True)\n"
                "args = parser.parse_args()\n"
                "args.report.with_suffix('.capture.json').write_text(json.dumps(dict(\n"
                "    script=Path(__file__).name, library_dir=args.library_dir,\n"
                "    build_profile=args.build_profile, rustc=args.rustc)))\n"
                "args.report.write_text(json.dumps(dict(passed=True, skipped=0, native_calls=1)))\n")
        compiler = self.root / "selected-rustc"
        real_stage = validate.Run.stage
        for mode in ("all", *matrix.MODES):
            for failed in (None, "native-build", "rustc"):
                with self.subTest(mode=mode, failed=failed):
                    output = self.root / f"remove-route-{mode}-{failed}"
                    output.mkdir()
                    dependencies = {}

                    def stage(run, name, command=None, **options):
                        if name in gates:
                            dependencies[name] = [row["name"] for row in options["depends"]]
                            return real_stage(run, name, command, **options)
                        result = {"temporary-directory": {"path": str(self.root)}, "manifest": self.data,
                                  "rustc": {"path": str(compiler)},
                                  "nextest-configuration": {"sha256": "fixture"}}.get(name, {})
                        item = {"name": name, "status": "failed" if name == failed else "passed",
                                "result": result}
                        run.summary["stages"].append(item)
                        return item

                    with patch.object(validate.Run, "stage", stage), \
                         patch.object(validate, "prepare_runtime_support", return_value=None), \
                         patch.object(validate, "owner_tests"):
                        returned = validate.validate(self.repo, output, self.root / "compiler", None,
                                                     consumer_mode=mode)
                    self.assertEqual(returned, 0 if failed is None else 1)
                    summary = json.loads((output / "summary.json").read_text())
                    for gate, script in gates.items():
                        self.assertEqual(dependencies[gate], ["native-build", "rustc"])
                        self.assertEqual(summary["plan"]["stages"].count(gate), 1)
                        self.assertEqual(summary["plan"]["reports"][gate], "native_calls")
                        rows = [row for row in summary["stages"] if row["name"] == gate]
                        self.assertEqual(len(rows), 1)
                        capture = output / "reports" / (gate + ".capture.json")
                        if failed is None:
                            self.assertEqual((rows[0]["status"], rows[0]["result"]["native_calls"]), ("passed", 1))
                            self.assertEqual(json.loads(capture.read_text()), {
                                "script": script, "library_dir": str(output / "native"),
                                "build_profile": "current-locked", "rustc": str(compiler)})
                        else:
                            self.assertEqual((rows[0]["status"], rows[0]["dependencies"]), ("blocked", [failed]))
                            self.assertFalse(capture.exists())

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

    def test_package_prepared_producer_requires_current_compiler_and_actual_replay(self):
        self.data["owners"].append({"package": matrix.qualification.A.PACKAGE, "modules": []})
        self.write_pair(native_source_producer=True, complete_consumers=True)
        with patch.object(validate, "manifest", return_value=self.data), \
             self.assertRaisesRegex(ValueError, "exact compiler checkout"):
            matrix.admit_package_report(self.repo, self.paths[1])
        with patch.object(validate, "manifest", return_value=self.data), \
             patch.object(preparation, "replay", side_effect=ValueError("changed actual producer")), \
             self.assertRaisesRegex(ValueError, "changed actual producer"):
            matrix.admit_package_report(self.repo, self.paths[1], self.repo)

    def test_package_rejects_legacy_or_implicit_source_layout_options(self):
        self.data["owners"].append({"package": matrix.qualification.A.PACKAGE, "modules": []})
        self.write_pair(complete_consumers=True)
        original = copy.deepcopy(self.summaries)
        for value in (None, "false", 0):
            self.summaries = copy.deepcopy(original)
            if value is None:
                del self.summaries[1]["plan"]["native_source_layout"]
            else:
                self.summaries[1]["plan"]["native_source_layout"] = value
            self.save()
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "complete current"):
                matrix.admit_package_report(self.repo, self.paths[1])

    def test_package_selected_layout_cannot_borrow_passed_headers(self):
        self.data["owners"].append({"package": matrix.qualification.A.PACKAGE, "modules": []})
        self.write_pair(native_archive=True, native_elf_naming=True,
                        native_source_producer=True, native_elf_shared=True,
                        complete_consumers=True, native_source_layout=True)
        with patch.object(validate, "manifest", return_value=self.data), \
             patch.object(matrix, "check_evidence") as replay, \
             self.assertRaisesRegex(ValueError, "source layout selection"):
            matrix.admit_package_report(self.repo, self.paths[1], self.repo)
        replay.assert_not_called()

    def test_package_current_v6_v7_and_runtime_obligations_cannot_be_omitted(self):
        self.data["owners"].append({"package": matrix.qualification.A.PACKAGE, "modules": []})
        self.data.update(sqlite_durable_session_v6=True, sqlite_owned_resource_v7=True)
        self.write_pair(complete_consumers=True)
        original = copy.deepcopy(self.summaries)
        for name in (matrix.sqlite_v6.STAGES[0], "sqlite-v6-container-lifecycle-controls",
                     matrix.sqlite_v7.STAGES[0], matrix.sqlite_v7.RUNTIME):
            self.summaries = copy.deepcopy(original)
            self.summaries[1]["stages"].remove(self.row(name, 1))
            self.save()
            with self.subTest(stage=name), \
                 patch.object(validate, "manifest", return_value=self.data), \
                 self.assertRaisesRegex(ValueError, "applicable stages"):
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

    def test_current_complete_matrix_covers_core_both_modes_and_sdk_default(self):
        data = validate.manifest(REPO)
        owners = {row["package"] for row in data["owners"]}
        self.assertTrue({"codex-api", "codex-hepta-context-compiler"} <= owners)
        plans = {mode: matrix.plan(data, mode, True, complete_consumers=True)
                 for mode in ("all", *matrix.MODES)}
        expected = {("codex-core", "default"), ("codex-core", "native"),
                    ("codex-extension-api", "default")}
        for mode, plan in plans.items():
            with self.subTest(mode=mode):
                covered = {(row["package"], row["mode"]) for row in plan["junit"].values()}
                self.assertLessEqual({row for row in expected if row[1] in plan["consumer_modes"]}, covered)
                self.assertNotIn(("codex-extension-api", "native"), covered)
                for name, row in plan["junit"].items():
                    if row.get("complete_support"):
                        self.assertIn(name + "-compiled-custody", plan["stages"])
                    if row["package"] == "codex-core":
                        for suffix in (*matrix.core_support.STAGE_SUFFIXES, *matrix.CORE_RUNTIME_SUFFIXES):
                            self.assertIn(name + suffix, plan["stages"])
                self.assertEqual(len(plan["stages"]), len(set(plan["stages"])))
        self.assertEqual(set(plans["all"]["stages"]),
                         set(plans["default"]["stages"]) | set(plans["native"]["stages"]))
        future = [*data["owners"], {"package": "codex-core", "modules": []}]
        self.assertNotIn("codex-core", matrix.qualification.supporting_packages(future))
        self.assertNotIn("codex-core", matrix.qualification.supporting_native_packages(future))
        import tomllib
        sdk = tomllib.loads((REPO / "codex-rs/ext/extension-api/Cargo.toml").read_text())
        self.assertNotIn("hia-native", sdk.get("features", {}))
        self.assertTrue((REPO / "codex-rs/ext/extension-api/tests").is_dir())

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

    def test_workflow_prepares_each_runner_and_completes_running_qualification(self):
        source = (REPO / ".github/workflows/hia-native.yml").read_text()
        self.assertIn('group: "${{ github.workflow }}::${{ github.event.pull_request.head.ref || github.ref_name }}"', source)
        self.assertIn("cancel-in-progress: false", source)
        self.assertNotIn("cancel-in-progress: true", source)
        self.assertIn('consumer_mode: [default, native]', source)
        self.assertIn("python3 -B source/hia/native_source_preparation.py", source)
        self.assertIn("source/hia/validate.py", source)
        self.assertIn('--native-source-preparation "${{ runner.temp }}/hia-source-producer-', source)
        self.assertIn("--native-archive source/hia/native_archive.selection.json", source)
        self.assertIn("--native-elf-naming source/hia/native_elf_naming.selection.json", source)
        self.assertIn("--native-elf-shared source/hia/native_elf_shared.selection.json", source)
        self.assertIn("--native-source-layout source/hia/native_source_layout.selection.json", source)
        consumers, aggregate = source.split("  native:\n", 1)
        for section, expected in (
                (consumers, ["--native-fd-link-receipt", "source/hia/native_fd_link_receipt.selection.json"]),
                (aggregate, ["--native-fd-link-receipt"])):
            with self.subTest(fd_receipt_arguments=expected):
                arguments = [line.strip().removesuffix("\\").split()
                             for line in section.splitlines()
                             if line.strip().startswith("--native-fd-link-receipt")]
                self.assertEqual(arguments, [expected])
        self.assertIn("--native-source-producer", aggregate)
        self.assertIn("--native-archive", aggregate)
        self.assertIn("--native-elf-naming", aggregate)
        self.assertIn("--native-elf-shared", aggregate)
        self.assertIn("--native-source-layout", aggregate)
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



    def test_source_layout_adds_abi_gate_and_preserves_every_existing_stage(self):
        for mode in ("all", *matrix.MODES):
            before = matrix.plan(self.data, mode, True, native_elf_naming=True)
            after = matrix.plan(self.data, mode, True, native_elf_naming=True, native_source_layout=True)
            self.assertEqual(set(after["stages"]) - set(before["stages"]), {"native-source-layout-abi"})
            self.assertEqual(after["junit"], before["junit"])
            self.assertEqual(after["reports"]["native-source-layout-abi"], "native_calls")
            self.assertFalse(before["native_source_layout"])
        for value in (1, "true", True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                matrix.plan(self.data, "all", True, native_source_layout=value)

    def test_source_layout_requires_dependencies_before_any_run(self):
        selection = self.repo / "hia/native_source_layout.selection.json"
        for extra in ({}, {"native_source_producer": selection}, {"native_elf_naming": selection}):
            with self.subTest(extra=extra), patch.object(validate, "Run") as run, self.assertRaises(ValueError):
                validate.validate(self.repo, self.root / "unused", None, None,
                                  native_source_layout=selection, **extra)
            run.assert_not_called()

    def test_source_layout_routes_builder_and_original_gate_in_every_mode(self):
        for mode in ("all", *matrix.MODES):
            output = self.root / ("layout-route-" + mode)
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
            selection = self.repo / "hia/native_source_layout.selection.json"
            naming = self.repo / "hia/native_elf_naming.selection.json"
            producer = self.repo / "hia/native_archive.selection.json"
            with patch.object(validate.Run, "stage", stage), \
                 patch.object(validate, "prepare_runtime_support", return_value=None), \
                 patch.object(validate, "owner_tests"):
                self.assertEqual(validate.validate(self.repo, output, self.root / "compiler", None,
                    consumer_mode=mode, native_source_producer=producer, native_elf_naming=naming,
                    native_source_layout=selection), 0)
            builder = commands["native-build"]
            self.assertEqual(builder[builder.index("--native-source-layout") + 1], selection)
            self.assertEqual(builder[builder.index("--native-source-producer") + 1], producer)
            self.assertEqual(builder[builder.index("--native-elf-naming") + 1], naming)
            self.assertEqual(commands["native-source-layout-abi"][1].name, "test_native_source_layout_abi.py")
            summary = json.loads((output / "summary.json").read_text())
            self.assertTrue(summary["plan"]["native_source_layout"])
            self.assertEqual(summary["native_source_layout_selection"]["sha256"], matrix.digest(selection))
            self.assertEqual(summary["external_configuration_hashes"][str(selection)], matrix.digest(selection))


class CoreWorkspaceMatrixRouteTests(unittest.TestCase):
    def test_core_replay_receives_complete_stage_and_inventory_bindings(self):
        for mode in matrix.MODES:
            for supporting in (False, True):
                with self.subTest(mode=mode, supporting=supporting), tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    (root / "reports").mkdir()
                    (root / "logs").mkdir()
                    name = mode + "-codex-core" + ("-complete-support" if supporting else "")
                    ids = [["codex-core::all", "first"], ["codex-core::all", "second"]]
                    xml = root / "reports" / (name + ".xml")
                    xml.write_text('<testsuites><testsuite tests="2">' + ''.join(
                        '<testcase classname="codex-core::all" name="' + case + '"/>'
                        for _, case in ids) + '</testsuite></testsuites>')
                    (root / "logs" / (name + ".stderr")).write_text("2 passed, 0 skipped\n")
                    inventory = {"path": "/bound/logs/" + name + "-runtime-compiled-custody.stdout",
                                 "sha256": "e" * 64}
                    current = {"name": name + "-runtime-compiled-custody", "status": "passed",
                               "result": {"inventory": inventory, "compiled_test_ids": ids}}
                    post = {"name": name + "-runtime-posthash", "status": "passed", "result": {}}
                    stages = [{"name": name, "result": {"tests": 2, "sha256": matrix.digest(xml)}},
                              {"name": name + "-compiled-custody", "result": {}}, current, post,
                              {"name": name + "-support-build", "result": {"fixture_only": True}},
                              {"name": name + "-support-posthash", "result": {"fixture_only": True}}]
                    summary = {"stages": stages, "plan": {"complete_consumer_gate_enabled": True,
                        "consumer_modes": [mode], "reports": {}, "junit": {name: {
                            "package": "codex-core", "mode": mode, "complete_support": supporting}}}}
                    def replay_workspace(actual_root, actual_name, actual_current, actual_post):
                        self.assertEqual((actual_root, actual_name), (root, name))
                        self.assertIs(actual_current, current)
                        self.assertIs(actual_post, post)
                        matrix.require(actual_current.get("status") == actual_post.get("status") == "passed",
                                       "runtime stage status is not bound")
                        self.assertEqual(actual_current["result"]["compiled_test_ids"], ids)
                        return {"fixture_only": True}
                    with patch.object(matrix.transport, "replay", return_value={}), \
                         patch.object(matrix.transport, "replay_bundle", return_value=({}, ids)), \
                         patch.object(matrix, "replay_supporting_owner", return_value={"tests": 2}), \
                         patch.object(matrix.core_workspace, "replay_runtime", side_effect=replay_workspace), \
                         patch.object(matrix.core_support, "replay_runtime", return_value={}) as helper:
                        matrix.check_evidence(root, root, summary)
                        selected = helper.call_args.args[2]
                        self.assertEqual(selected, {"inventory": inventory["path"],
                            "inventory_sha256": inventory["sha256"], "selected_test_ids": ids})
                        post["status"] = "failed"
                        with self.assertRaisesRegex(ValueError, "runtime stage status is not bound"):
                            matrix.check_evidence(root, root, summary)




class CoreOrdinaryCustodyTests(unittest.TestCase):
    """Real retained-file/JUnit replay; synthetic ELFs are never executed."""
    def fixture(self, native=False):
        from types import SimpleNamespace
        temporary = tempfile.TemporaryDirectory(prefix="ordinary-core-custody-")
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        output, target = root / "output", root / "target"
        (output / "logs").mkdir(parents=True)
        (output / "reports").mkdir()
        target.mkdir()
        for name in ("core-test", "core-helper"):
            artifact = target / name
            artifact.write_bytes(b"\x7fELFsynthetic custody fixture, never executed: " + name.encode())
            artifact.chmod(0o700)
        mode = "native" if native else "default"
        name = mode + "-codex-core"
        inventory = output / "logs" / (name + "-compiled-custody.stdout")
        data = {"test-count": 2, "rust-build-meta": {
            "target-directory": str(target), "build-directory": str(target),
            "non-test-binaries": {"core-fixture": [{"name": "core-helper", "kind": "bin", "path": "core-helper"}]}},
            "rust-suites": {"codex-core": {"binary-id": "codex-core", "package-name": "codex-core",
                "status": "listed", "binary-path": str(target / "core-test"), "cwd": str(root / "source"),
                "testcases": {case: {"kind": "test", "ignored": ignored,
                    "filter-match": {"status": "matches"}} for case, ignored in (("first", False), ("ignored", True))}}}}
        inventory.write_text(json.dumps(data))
        configuration = output / "nextest.toml"
        configuration.write_text('[profile.local]\nretries=0\n')
        run = SimpleNamespace(output=output, summary={"output_root": str(output),
                              "cargo_targets": {"default": str(target), "native": str(target)}})
        C = matrix.qualification.C
        bundle = C.capture(run, inventory, "codex-core", name)
        original = {"name": name + "-compiled-custody", "status": "passed", "result": {
            "inventory": C.identity(inventory), "configuration": C.identity(configuration),
            "compiled_test_ids": bundle["compiled_test_ids"], "preserved": bundle}}
        relocated = output / "logs" / (name + "-runtime-compiled-custody.stdout")
        data["rust-suites"]["codex-core"]["cwd"] = str(root / "runtime")
        relocated.write_text(json.dumps(data))
        current = {"name": name + "-runtime-compiled-custody", "status": "passed",
                   "result": {**original["result"], "inventory": C.identity(relocated)}}
        xml = output / "reports" / (name + ".xml")
        xml.write_text('<testsuites><testsuite tests="2"><testcase classname="codex-core" name="first"/>'
                       '<testcase classname="codex-core" name="ignored"/></testsuite></testsuites>')
        (output / "logs" / (name + ".stderr")).write_text("2 passed, 0 skipped\n")
        return root, run, name, original, current, xml

    def test_actual_execution_keeps_original_capture_replayable(self):
        for native in (False, True):
            with self.subTest(native=native):
                root, run, name, original, current, xml = self.fixture(native)
                self.assertNotIn("actual_ELFs_after_execution", original["result"])
                with self.assertRaisesRegex(ValueError, "actual tested ELFs"):
                    matrix.replay_core_custody(run.output, run.summary, original)
                matrix.qualification.verify_execution(current, xml, original_stage=original)
                self.assertEqual(original["result"]["actual_ELFs_after_execution"],
                                 current["result"]["actual_ELFs_after_execution"])
                raw, ids = matrix.replay_core_custody(run.output, run.summary, original)
                self.assertEqual(ids, [["codex-core", "first"], ["codex-core", "ignored"]])
                self.assertEqual(raw["rust-suites"]["codex-core"]["cwd"], str(root / "source"))
                entry = next(row for row in run.summary["preserved_bundles"][0]["executables"])
                preserved = Path(entry["preserved"]["path"])
                preserved.write_bytes(preserved.read_bytes() + b"changed")
                with self.assertRaisesRegex(ValueError, "bytes or mode changed"):
                    matrix.replay_core_custody(run.output, run.summary, original)

    def test_another_capture_cannot_receive_execution_proof(self):
        root, run, name, original, current, xml = self.fixture()
        foreign = copy.deepcopy(original)
        foreign["result"]["compiled_test_ids"].append(["codex-core", "foreign"])
        with self.assertRaisesRegex(ValueError, "original captured bundle"):
            matrix.qualification.verify_execution(current, xml, original_stage=foreign)
        self.assertNotIn("actual_ELFs_after_execution", foreign["result"])

    def test_noncomplete_matrix_replays_full_custody_and_rejects_duplicate_junit(self):
        root, run, name, original, current, xml = self.fixture()
        matrix.qualification.verify_execution(current, xml, original_stage=original)
        post = {"name": name + "-runtime-posthash", "status": "passed", "result": {}}
        product = {"name": name, "status": "passed", "result": {"tests": 2, "sha256": matrix.digest(xml)}}
        run.summary.update({"stages": [original, current, post, product,
            {"name": name + "-support-build", "result": {}},
            {"name": name + "-support-posthash", "result": {}}], "plan": {
                "complete_consumer_gate_enabled": False, "consumer_modes": ["default"],
                "reports": {}, "junit": {name: {"package": "codex-core", "mode": "default"}}}})
        with patch.object(matrix.core_workspace, "replay_runtime", return_value={}), \
             patch.object(matrix.core_support, "replay_runtime", return_value={}):
            matrix.check_evidence(root, run.output, run.summary)
            xml.write_text(xml.read_text().replace('name="ignored"', 'name="first"'))
            product["result"]["sha256"] = matrix.digest(xml)
            with self.assertRaisesRegex(ValueError, "JUnit differs from exact"):
                matrix.check_evidence(root, run.output, run.summary)

    def test_direct_core_plan_requires_custody_in_both_completeness_modes(self):
        data = {"lock": {"modules": []}, "domain_abi_modules": [], "platform_components": [],
                "owners": [{"package": package, "modules": []} for package in
                           ("codex-core", matrix.fixtures.artifact_fixture_policy.PACKAGE)]}
        for complete in (False, True):
            for mode in matrix.MODES:
                with self.subTest(complete=complete, mode=mode):
                    plan = matrix.plan(data, mode, True, complete_consumers=complete)
                    label = mode + "-codex-core"
                    self.assertEqual(plan["stages"].count(label + "-compiled-custody"), 1)
                    for suffix in (*matrix.core_support.STAGE_SUFFIXES, *matrix.CORE_RUNTIME_SUFFIXES):
                        self.assertIn(label + suffix, plan["stages"])



class SourceLayoutAdmissionTests(unittest.TestCase):
    """File-based admission fixtures; these never claim native execution."""
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo, self.run = self.root / "repo", self.root / "run"
        for name in (self.repo / "hia", self.run / "native/native-producer", self.run / "reports"):
            name.mkdir(parents=True)
        self.selection = self.repo / "hia/native_source_layout.selection.json"
        self.selection.write_text(json.dumps({"kernel_image_sha256": "a" * 64}))
        self.producer = self.run / "native/native-producer/producer-receipt.json"
        self.build = self.run / "native/build.json"
        self.report = self.run / "reports/native-source-layout-abi.json"

    def positive(self):
        self.producer.write_text(json.dumps({"schema": "codex.hia.native-source-producer.v6"}))
        self.build.write_text(json.dumps({"status": "built", "source_package_framing": matrix.layout.MODE,
            "native_producer_receipt_sha256": matrix.digest(self.producer)}))
        value = {"schema": "codex.hia.native-source-layout-abi.v1", "passed": True, "skipped": 0,
                 "native_calls": 563, "case_count": 563, "inputs_unchanged": True,
                 "original_limits_preserved": True, "product_qualified": False, "production_selected": False,
                 "build_report_sha256": matrix.digest(self.build),
                 "selection_sha256": matrix.digest(self.selection), "library_sha256": "a" * 64}
        self.report.write_text(json.dumps(value))
        return value, {"native_source_layout_selection": {"path": str(self.selection),
                       "sha256": matrix.digest(self.selection)}}

    def test_selection_build_and_full_count_bindings_are_required(self):
        value, summary = self.positive()
        matrix.admit_source_layout(self.repo, self.run, summary, True)
        for key, bad in (("native_calls", 562), ("case_count", 562), ("skipped", 1), ("passed", False),
                         ("inputs_unchanged", False), ("original_limits_preserved", False),
                         ("product_qualified", True), ("production_selected", True),
                         ("build_report_sha256", "0" * 64), ("selection_sha256", "0" * 64),
                         ("library_sha256", "0" * 64)):
            value, summary = self.positive()
            value[key] = bad
            self.report.write_text(json.dumps(value))
            with self.subTest(key=key), self.assertRaises(ValueError):
                matrix.admit_source_layout(self.repo, self.run, summary, True)

    def test_unselected_missing_and_rehashed_legacy_claims_are_rejected(self):
        value, summary = self.positive()
        with self.assertRaises(ValueError):
            matrix.admit_source_layout(self.repo, self.run, summary, False)
        with self.assertRaises(ValueError):
            matrix.admit_source_layout(self.repo, self.run, {}, False)
        with self.assertRaises(ValueError):
            matrix.admit_source_layout(self.repo, self.run, {}, True)
        self.producer.write_text(json.dumps({"schema": "codex.hia.native-source-producer.v5"}))
        build = json.loads(self.build.read_bytes())
        build["native_producer_receipt_sha256"] = matrix.digest(self.producer)
        self.build.write_text(json.dumps(build))
        value["build_report_sha256"] = matrix.digest(self.build)
        self.report.write_text(json.dumps(value))
        with self.assertRaises(ValueError):
            matrix.admit_source_layout(self.repo, self.run, summary, True)

    def test_native_aggregate_admission_is_available_from_the_isolated_matrix_entry(self):
        value, summary = self.positive()
        schema = "codex.hia.native-source-producer-batches.v2"
        self.producer.write_text(json.dumps({"schema": schema}))
        build = json.loads(self.build.read_bytes())
        build.update(native_producer_batch_schema=schema,
                     native_producer_receipt_sha256=matrix.digest(self.producer))
        self.build.write_text(json.dumps(build))
        summary_path = self.run / "summary.json"
        summary_path.write_text(json.dumps(summary))
        # This deliberately incomplete build must reach the real native admission.
        # A missing tests directory import must not be hidden by this test runner.
        code = ("import json, sys; from pathlib import Path; "
                "sys.path[:0] = [sys.argv[1], sys.argv[5]]; import validation_matrix as matrix; "
                "matrix.admit_source_layout(Path(sys.argv[2]), Path(sys.argv[3]), "
                "json.loads(Path(sys.argv[4]).read_text()), True)")
        result = subprocess.run([sys.executable, "-I", "-B", "-c", code,
                                 str(Path(matrix.__file__).resolve().parent), str(self.repo),
                                 str(self.run), str(summary_path),
                                 str(Path(provenance.__file__).resolve().parent)],
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("RuntimeError: native build schema/mode is not admitted", result.stderr)
        self.assertNotIn("ModuleNotFoundError", result.stderr)

    def test_native_aggregate_requires_actual_children_not_only_rehashed_headers(self):
        import native_producer_admission
        value, summary = self.positive()
        schema = "codex.hia.native-source-producer-batches.v2"
        self.producer.write_text(json.dumps({"schema": schema}))
        build = json.loads(self.build.read_bytes())
        build.update(native_producer_batch_schema=schema,
                     native_producer_receipt_sha256=matrix.digest(self.producer))
        self.build.write_text(json.dumps(build))
        value["build_report_sha256"] = matrix.digest(self.build)
        self.report.write_text(json.dumps(value))
        with patch.object(native_producer_admission, "admit",
                               side_effect=ValueError("actual child evidence absent")) as gate:
            with self.assertRaisesRegex(ValueError, "actual child evidence absent"):
                matrix.admit_source_layout(self.repo, self.run, summary, True)
            gate.assert_called_once_with(self.run / "native", build, self.repo / "hia")
        build.pop("native_producer_batch_schema")
        self.build.write_text(json.dumps(build))
        with self.assertRaisesRegex(ValueError, "producer differs"):
            matrix.admit_source_layout(self.repo, self.run, summary, True)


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


if __name__ == "__main__":
    unittest.main()
