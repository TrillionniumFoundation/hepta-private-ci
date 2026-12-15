"""Reject incomplete or mismatched native repair evidence."""

from collections import Counter
import copy
import gzip
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).with_name("hepta_native_repair.py")
SPEC = importlib.util.spec_from_file_location("hepta_native_repair", SCRIPT)
repair = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(repair)


class EvidenceValidationTests(unittest.TestCase):
    def event(self, number=8585):
        return {
            "number": number,
            "pull_request": {
                "head": {
                    "repo": {"full_name": repair.REPOSITORY},
                    "ref": repair.PR_BRANCHES[number],
                    "sha": "a" * 40,
                },
                "base": {"repo": {"full_name": repair.REPOSITORY}, "sha": "b" * 40},
            },
        }

    def env(self):
        return {
            "GITHUB_EVENT_NAME": "pull_request",
            "GITHUB_REPOSITORY": repair.REPOSITORY,
        }

    def inventory(self):
        return {
            "test-count": 2,
            "rust-suites": {
                "pkg": {
                    "package-name": "pkg",
                    "binary-id": "pkg",
                    "status": "listed",
                    "testcases": {
                        "pass": {
                            "ignored": False,
                            "filter-match": {"status": "matches"},
                        },
                        "original_ignore": {
                            "ignored": True,
                            "filter-match": {"status": "mismatch", "reason": "ignored"},
                        },
                    },
                }
            },
        }

    def test_exact_two_existing_pr_head_pairs(self):
        for number in repair.PR_BRANCHES:
            self.assertEqual(
                repair.event_identity(self.event(number), self.env())["pr"], number
            )

    def test_actual_8585_event_uses_the_complete_branch_ref(self):
        event = self.event()
        event["pull_request"]["head"].update(
            ref="integration/rust-neuron-source-next-20261212-e6cc",
            sha="947de03e800f72732b7718bb8ff74be4c3c6bec5",
        )
        self.assertEqual(
            repair.event_identity(event, self.env())["head"],
            "947de03e800f72732b7718bb8ff74be4c3c6bec5",
        )
        event["pull_request"]["head"]["ref"] = "rust-neuron-source-next"
        with self.assertRaises(ValueError):
            repair.event_identity(event, self.env())

    def test_hia_branch_and_other_pr_are_refused(self):
        event = self.event()
        event["pull_request"]["head"]["ref"] = "hia/new-branch"
        with self.assertRaises(ValueError):
            repair.event_identity(event, self.env())
        event = self.event()
        event["number"] = 9000
        with self.assertRaises(ValueError):
            repair.event_identity(event, self.env())

    def test_fork_and_privileged_event_are_refused(self):
        event = self.event()
        event["pull_request"]["head"]["repo"]["full_name"] = "other/fork"
        with self.assertRaises(ValueError):
            repair.event_identity(event, self.env())
        env = self.env()
        env["GITHUB_EVENT_NAME"] = "pull_request_target"
        with self.assertRaises(ValueError):
            repair.event_identity(self.event(), env)

    def test_default_inventory_preserves_original_ignored_case(self):
        inventory = repair.inventory_cases(self.inventory(), {"pkg"})
        self.assertEqual(inventory["expected"], [["pkg", "pass"]])
        self.assertEqual(inventory["ignored"][0]["name"], "original_ignore")

    def test_default_nonignored_filter_is_refused(self):
        document = self.inventory()
        document["rust-suites"]["pkg"]["testcases"]["pass"]["filter-match"] = {
            "status": "mismatch",
            "reason": "expression",
        }
        with self.assertRaises(ValueError):
            repair.inventory_cases(document, {"pkg"})

    def test_incomplete_binary_and_package_inventory_are_refused(self):
        for document, packages in (
            (self.inventory(), {"pkg", "missing"}),
            (self.inventory(), {"wrong"}),
        ):
            with self.assertRaises(ValueError):
                repair.inventory_cases(document, packages)
        document = self.inventory()
        document["rust-suites"]["pkg"]["status"] = "skipped"
        with self.assertRaises(ValueError):
            repair.inventory_cases(document, {"pkg"})

    def test_inventory_count_drift_is_refused(self):
        document = self.inventory()
        document["test-count"] = 1
        with self.assertRaises(ValueError):
            repair.inventory_cases(document, {"pkg"})

    def test_original_feature_case_is_required_exactly(self):
        document = self.inventory()
        cases = document["rust-suites"]["pkg"]["testcases"]
        cases[repair.FEATURE_CASE] = cases.pop("pass")
        self.assertEqual(
            repair.inventory_cases(document, {"pkg"}, feature=True)["expected_count"], 1
        )
        with self.assertRaises(ValueError):
            repair.inventory_cases(self.inventory(), {"pkg"}, feature=True)

    def test_external_coordinate_drift_is_visible(self):
        original = b'[[package]]\nname="external"\nversion="1.0.0"\nsource="registry+url"\nchecksum="abc"\n'
        base = repair.external_dependencies(original)
        self.assertEqual(
            base, Counter({("external", "1.0.0", "registry+url", "abc"): 1})
        )
        for old, new in (
            (b"1.0.0", b"1.0.1"),
            (b"registry+url", b"registry+other"),
            (b"abc", b"changed"),
        ):
            self.assertNotEqual(
                base, repair.external_dependencies(original.replace(old, new))
            )
        with self.assertRaises(ValueError):
            repair.external_dependencies(
                b'[[package]]\nname="workspace"\nversion="1"\n'
            )

    def test_junit_missing_extra_duplicate_failure_skip_and_retry_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "junit.xml"
            success = '<testcase classname="pkg" name="pass"/>'
            for inner in (
                "",
                success + success,
                success + '<testcase classname="pkg" name="other"/>',
                *(
                    '<testcase classname="pkg" name="pass"><' + node + "/></testcase>"
                    for node in (
                        "failure",
                        "error",
                        "skipped",
                        "flakyFailure",
                        "rerunFailure",
                    )
                ),
            ):
                with self.subTest(inner=inner):
                    path.write_text(
                        "<testsuites><testsuite>" + inner + "</testsuite></testsuites>"
                    )
                    self.assertFalse(
                        repair.junit_receipt(path, [["pkg", "pass"]])[
                            "exact_identity_pass"
                        ]
                    )
            path.write_text(
                "<testsuites><testsuite>" + success + "</testsuite></testsuites>"
            )
            self.assertTrue(
                repair.junit_receipt(path, [["pkg", "pass"]])["exact_identity_pass"]
            )


class PrivateGitEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary.name)
        self.checkout = self.directory / "checkout"
        self.checkout.mkdir()
        subprocess.run(["git", "init", "-q", str(self.checkout)], check=True)
        (self.checkout / "codex-rs/state").mkdir(parents=True)
        (self.checkout / "codex-rs/state/lib.rs").write_text("pub fn actual() {}\n")
        (self.checkout / "codex-rs/Cargo.lock").write_text(
            '[[package]]\nname="external"\nversion="1.0.0"\nsource="registry+url"\nchecksum="abc"\n'
        )
        (self.checkout / ".gitignore").write_text("target/\n")
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@invalid",
            "commit",
            "-qm",
            "fixture",
        )
        self.head = self.git("rev-parse", "HEAD").decode().strip()
        self.identity = {
            "pr": 8467,
            "head": self.head,
            "branch": repair.PR_BRANCHES[8467],
            "base": self.head,
        }

    def tearDown(self):
        self.temporary.cleanup()

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.checkout)

    def evidence(self, label="evidence"):
        return repair.Evidence(self.checkout, self.directory / label, self.identity)

    def test_private_copy_snapshot_includes_new_source_without_touching_checkout(self):
        evidence = self.evidence()
        (evidence.root / "codex-rs/state/new.rs").write_text("pub struct New;\n")
        snapshot = evidence.snapshot("new")
        with gzip.open(evidence.out / snapshot["inputs"], "rt") as stream:
            rows = [json.loads(line) for line in stream]
        self.assertTrue(any(row["path"] == "codex-rs/state/new.rs" for row in rows))
        self.assertFalse((self.checkout / "codex-rs/state/new.rs").exists())
        self.assertEqual(self.git("rev-parse", "HEAD").decode().strip(), self.head)
        self.assertEqual(self.git("status", "--porcelain"), b"")

    def test_dirty_original_checkout_is_refused(self):
        (self.checkout / "codex-rs/state/lib.rs").write_text("changed\n")
        with self.assertRaises(ValueError):
            self.evidence()

    def test_wrong_exact_head_is_refused(self):
        self.identity["head"] = "a" * 40
        with self.assertRaises(ValueError):
            self.evidence()

    def test_command_failure_and_source_mutation_stay_nonzero(self):
        evidence = self.evidence()
        failure = evidence.run("fail", [sys.executable, "-c", "raise SystemExit(7)"])
        self.assertEqual(failure["exit_code"], 7)
        mutation = evidence.run(
            "mutate",
            [
                sys.executable,
                "-c",
                "from pathlib import Path; Path('codex-rs/state/lib.rs').write_text('changed')",
            ],
        )
        self.assertEqual(mutation["process_exit_code"], 0)
        self.assertEqual(mutation["exit_code"], 125)

    def test_exhausted_budget_does_not_run_a_command(self):
        evidence = self.evidence()
        result = evidence.run(
            "budget", [sys.executable, "-c", "raise SystemExit(0)"], deadline=0
        )
        self.assertEqual(result["exit_code"], 124)
        self.assertIn("not_run", result)

    def test_nondefault_cargo_target_does_not_move_original_nextest_store(self):
        evidence = self.evidence()
        config = evidence.root / "codex-rs/.config"
        config.mkdir()
        (config / "nextest.toml").write_text(
            '[profile.local.junit]\npath = "junit.xml"\n'
        )
        target = self.directory / "external-cargo-target"
        workspace = evidence.root / "codex-rs"
        actual = repair.native_junit_path(
            evidence.root,
            {"workspace_root": str(workspace), "target_directory": str(target)},
        )
        self.assertEqual(actual, workspace / "target/nextest/local/junit.xml")
        self.assertNotEqual(actual, target / "nextest/local/junit.xml")

    def test_declared_store_and_relative_junit_path_follow_original_config(self):
        evidence = self.evidence()
        workspace = evidence.root / "codex-rs"
        (workspace / ".config").mkdir()
        (workspace / ".config/nextest.toml").write_text(
            '[store]\ndir = "reports/nextest"\n'
            '[profile.local.junit]\npath = "results/junit.xml"\n'
        )
        self.assertEqual(
            repair.native_junit_path(evidence.root, {"workspace_root": str(workspace)}),
            workspace / "reports/nextest/local/results/junit.xml",
        )

    def test_nextest_store_cannot_escape_the_private_workspace(self):
        evidence = self.evidence()
        workspace = evidence.root / "codex-rs"
        (workspace / ".config").mkdir()
        for store in ("../outside", str(self.directory / "outside"), "", 7):
            with self.subTest(store=store):
                (workspace / ".config/nextest.toml").write_text(
                    "[store]\ndir = " + json.dumps(store) + "\n"
                    '[profile.local.junit]\npath = "junit.xml"\n'
                )
                with self.assertRaises(ValueError):
                    repair.native_junit_path(
                        evidence.root, {"workspace_root": str(workspace)}
                    )

    def test_junit_workspace_must_match_the_exact_private_source(self):
        evidence = self.evidence()
        for metadata in (
            {},
            {"workspace_root": "codex-rs"},
            {"workspace_root": str(self.checkout / "codex-rs")},
        ):
            with self.subTest(metadata=metadata), self.assertRaises(ValueError):
                repair.native_junit_path(evidence.root, metadata)

    def test_native_receipt_reads_the_workspace_store_with_external_build_target(self):
        evidence = self.evidence()
        workspace = evidence.root / "codex-rs"
        (workspace / ".config").mkdir()
        (workspace / ".config/nextest.toml").write_text(
            '[profile.local.junit]\npath = "junit.xml"\n'
        )
        inventory = EvidenceValidationTests().inventory()
        repair.write_json(evidence.out / "listed.json", inventory)

        def execute(*args, **kwargs):
            started = time.time_ns()
            junit = workspace / "target/nextest/local/junit.xml"
            junit.parent.mkdir(parents=True)
            junit.write_text(
                '<testsuites><testsuite><testcase classname="pkg" name="pass"/>'
                "</testsuite></testsuites>"
            )
            return {
                "exit_code": 0,
                "started_unix_ns": started,
                "finished_unix_ns": time.time_ns(),
            }

        with (
            patch.object(evidence, "checked", return_value={"stdout": "listed.json"}),
            patch.object(evidence, "run", side_effect=execute),
        ):
            repair.native_test(
                evidence,
                "fixture-native",
                {"pkg"},
                {
                    "workspace_root": str(workspace),
                    "target_directory": str(self.directory / "external-cargo-target"),
                },
            )
        self.assertTrue(
            evidence.summary["native"]["fixture-native"]["exact_identity_pass"]
        )
        self.assertTrue((evidence.out / "fixture-native.junit.xml").is_file())

    def test_rust_commands_cannot_use_pid_termination_budget(self):
        evidence = self.evidence()
        with self.assertRaises(ValueError):
            evidence.run("forbidden-native-deadline", ["cargo", "check"], deadline=0)

    def test_verify_receipt_requires_success_and_complete_source_count(self):
        evidence = self.evidence()
        (evidence.root / "CALLERS.toml").write_text('source_roots=["codex-rs/state"]\n')
        proof = {
            "schema": "hepta.caller-proof-receipt.v2",
            "status": "PASS_HEPTA_CALLER_CLOSED_SET",
            "authorityGranted": False,
            "privilegedInventory": [{"id": "fixture"}],
            "boundaries": [{"id": "fixture"}],
            "rustFilesScanned": 1,
        }
        repair.write_json(evidence.out / "verify.stdout.log", proof)
        command = {"exit_code": 0, "stdout": "verify.stdout.log"}
        self.assertEqual(repair.caller_receipt(evidence, command)["status"], "verified")
        proof["rustFilesScanned"] = 2
        repair.write_json(evidence.out / "verify.stdout.log", proof)
        with self.assertRaises(ValueError):
            repair.caller_receipt(evidence, command)
        self.assertEqual(
            repair.caller_receipt(evidence, {"exit_code": 1})["status"],
            "not_produced_by_successful_verify",
        )

    def test_synthetic_format_base_does_not_change_actual_source(self):
        evidence = self.evidence()
        tested = evidence.snapshot("tested")
        commit, scope = repair.formatting_base(evidence, tested)
        self.assertEqual(scope, {"codex-rs/state/lib.rs"})
        self.assertEqual(evidence.tree(), tested["tree"])
        self.assertEqual(evidence.git("rev-parse", "HEAD").decode().strip(), self.head)
        self.assertEqual(evidence.changed_paths(commit, tested["tree"]), scope)

    def prepared(self):
        evidence = self.evidence("prepare")
        lock = evidence.root / "codex-rs/Cargo.lock"
        lock.write_text(
            lock.read_text() + '\n[[package]]\nname="workspace"\nversion="0.0.0"\n'
        )
        generated = evidence.snapshot("generated")
        bundle = evidence.export(generated, "prepared")
        bundle.update(
            ready=True,
            run_id=evidence.summary["run_id"],
            run_attempt=evidence.summary["run_attempt"],
            external_dependencies_unchanged=True,
            generated=generated,
        )
        repair.write_json(evidence.out / "prepared.json", bundle)
        return evidence, bundle

    def test_generated_locks_reconstruct_the_same_tree(self):
        original, bundle = self.prepared()
        native = self.evidence("native")
        repair.apply_prepared(native, original.out)
        self.assertEqual(native.tree(), bundle["tree"])
        self.assertEqual(self.git("status", "--porcelain"), b"")

    def test_stale_lock_artifact_identity_is_rejected(self):
        original, bundle = self.prepared()
        bundle["identity"] = copy.deepcopy(bundle["identity"])
        bundle["identity"]["head"] = "b" * 40
        repair.write_json(original.out / "prepared.json", bundle)
        with self.assertRaises(ValueError):
            repair.apply_prepared(self.evidence("native"), original.out)

    def test_tampered_lock_patch_is_rejected(self):
        original, _ = self.prepared()
        with (original.out / "prepared.patch").open("ab") as stream:
            stream.write(b"tampered\n")
        with self.assertRaises(ValueError):
            repair.apply_prepared(self.evidence("native"), original.out)

    def test_export_keeps_tested_and_changed_final_source_distinct(self):
        evidence = self.evidence()
        evidence.snapshot("tested")
        (evidence.root / "codex-rs/state/lib.rs").write_text("pub fn formatted() {}\n")
        evidence.finish()
        self.assertFalse(evidence.summary["final_matches_tested"])
        self.assertTrue(evidence.summary["checkout_unchanged"])
        self.assertEqual(evidence.summary["export"]["paths"], ["codex-rs/state/lib.rs"])


if __name__ == "__main__":
    unittest.main()
