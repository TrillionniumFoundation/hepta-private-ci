"""Coverage, immutable-source, helper relocation, and required fan-in regressions."""

import copy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import hepta_ci_archive as archive


class ArchiveCoverageTests(unittest.TestCase):
    def test_inventory_uses_nextest_filters_and_ignore_policy(self):
        value = {
            "rust-suites": {
                "binary": {
                    "testcases": {
                        "run": {
                            "ignored": False,
                            "filter-match": {"status": "matches"},
                        },
                        "ignored": {
                            "ignored": True,
                            "filter-match": {"status": "matches"},
                        },
                        "other-shard": {
                            "ignored": False,
                            "filter-match": {"status": "mismatch"},
                        },
                    }
                }
            }
        }
        self.assertEqual(archive.inventory(value), [["binary", "run"]])

    def test_partition_union_is_exact_and_disjoint(self):
        whole = [["binary", str(index)] for index in range(16)]
        parts = [whole[index::4] for index in range(4)]
        archive.validate_coverage(whole, parts)
        for changed in (
            parts[:3],
            [[], *parts[1:]],
            [parts[0] + parts[1][:1], *parts[1:]],
            [parts[0][1:], *parts[1:]],
            [parts[0] + [["unknown", "test"]], *parts[1:]],
        ):
            with self.subTest(parts=changed), self.assertRaises(ValueError):
                archive.validate_coverage(whole, changed)


class ArchiveWorkflowTests(unittest.TestCase):
    def bootstrap(self, needs, full):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github/workflows/hepta-scoped-native.yml").read_text()
        block = workflow.split(
            "name: Require both preparation and every execution shard\n", 1
        )[1]
        block = block.split("        run: |\n", 1)[1].split("      - name:", 1)[0]
        command = "\n".join(line[10:] for line in block.splitlines())
        return subprocess.run(
            ["bash", "-euc", command],
            cwd=root,
            env={
                **os.environ,
                "NEEDS": json.dumps(needs),
                "FULL_WORKSPACE": full,
                "PYTHONPATH": str(root / "scripts"),
            },
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    def test_real_workflow_rejects_a_failed_or_missing_matrix_before_admission(self):
        needs = {"prepare": {"result": "success"}, "shard": {"result": "success"}}
        for full in ("true", "false"):
            self.assertEqual(self.bootstrap(needs, full).returncode, 0)
        for result in ("failure", "cancelled", "skipped"):
            with self.subTest(result=result):
                self.assertNotEqual(
                    self.bootstrap(
                        {**needs, "shard": {"result": result}}, "true"
                    ).returncode,
                    0,
                )
        self.assertNotEqual(
            self.bootstrap({"prepare": {"result": "success"}}, "true").returncode, 0
        )

    def test_real_workflow_requires_an_explicit_archive_decision(self):
        needs = {"prepare": {"result": "success"}, "shard": {"result": "success"}}
        for full in ("", "TRUE", "0"):
            with self.subTest(full=full):
                self.assertNotEqual(self.bootstrap(needs, full).returncode, 0)


class ArchiveIdentityTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name) / "source"
        self.root.mkdir()
        self.git("init", "-q")
        self.git("config", "user.email", "archive@example.invalid")
        self.git("config", "user.name", "Archive fixture")
        (self.root / "input").write_text("frozen\n")
        self.git("add", "input")
        self.git("commit", "-qm", "fixture")
        self.sha = self.git("rev-parse", "HEAD")
        self.tree = self.git("rev-parse", "HEAD^{tree}")
        self.output = Path(self.directory.name) / "archive"
        self.results = Path(self.directory.name) / "results"
        self.tests = [["binary", str(index)] for index in range(4)]
        self.manifest = {
            "schema": archive.SCHEMA,
            "tested_sha": self.sha,
            "base_sha": self.sha,
            "tree": self.tree,
            "inventory": self.tests,
            "partitions": [[test] for test in self.tests],
            "packages": [],
            "helpers": [],
        }
        archive.write_json(self.output / archive.MANIFEST, self.manifest)
        self.digest = archive.runtime.file_digest(self.output / archive.MANIFEST)
        self.receipts = []
        for index in range(4):
            self.receipts.append(
                {
                    "index": index,
                    "manifest_sha256": self.digest,
                    "command_record": {
                        "source_sha": self.sha,
                        "tested_sha": self.sha,
                        "base_sha": self.sha,
                        "lane": "source-head",
                        "status": "passed",
                        "exit_code": 0,
                        "command_exit_code": 0,
                        "timed_out": False,
                        "output_limit_exceeded": False,
                        "minimum_tests": 1,
                        "observed_passed_tests": 1,
                        "observed_failed_tests": 0,
                        "before": {
                            "commit": self.sha,
                            "tree": self.tree,
                            "dirty": False,
                        },
                        "after": {
                            "commit": self.sha,
                            "tree": self.tree,
                            "dirty": False,
                        },
                        "command": [
                            "just",
                            "test",
                            "--partition",
                            f"hash:{index + 1}/4",
                        ],
                    },
                }
            )
        self.write_receipts(self.receipts)
        self.needs = {"prepare": {"result": "success"}, "shard": {"result": "success"}}

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-C", str(self.root), *args], text=True
        ).strip()

    def write_receipts(self, receipts):
        for index, receipt in enumerate(receipts):
            archive.write_json(self.results / f"shard-{index}.json", receipt)

    def verify(self, needs=None):
        archive.verify_results(
            self.root,
            self.sha,
            self.sha,
            self.output,
            self.results,
            self.needs if needs is None else needs,
        )

    def test_complete_execution_receipts_pass(self):
        self.verify()

    def test_prepare_or_one_matrix_failure_cannot_pass(self):
        for name in self.needs:
            for result in ("failure", "cancelled", "skipped"):
                changed = copy.deepcopy(self.needs)
                changed[name]["result"] = result
                with (
                    self.subTest(name=name, result=result),
                    self.assertRaises(ValueError),
                ):
                    self.verify(changed)
        for changed in (
            {},
            {"prepare": {"result": "success"}},
            {**self.needs, "extra": {"result": "success"}},
        ):
            with self.subTest(needs=changed), self.assertRaises(ValueError):
                self.verify(changed)

    def test_missing_duplicate_and_foreign_partition_receipts_fail(self):
        (self.results / "shard-3.json").unlink()
        with self.assertRaisesRegex(ValueError, "four execution"):
            self.verify()
        self.write_receipts(self.receipts)
        for key, value in (("index", 0), ("manifest_sha256", "another-archive")):
            changed = copy.deepcopy(self.receipts)
            changed[3][key] = value
            self.write_receipts(changed)
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.verify()

    def test_success_status_requires_real_completed_test_counts_and_identity(self):
        for key, value in (
            ("source_sha", "a" * 40),
            ("tested_sha", "b" * 40),
            ("base_sha", "c" * 40),
            ("lane", "base-merge"),
            ("status", "running"),
            ("exit_code", 1),
            ("command_exit_code", -9),
            ("timed_out", True),
            ("output_limit_exceeded", True),
            ("minimum_tests", 0),
            ("observed_passed_tests", 0),
            ("observed_passed_tests", 2),
            ("observed_passed_tests", True),
            ("observed_failed_tests", 1),
            ("after", {"commit": self.sha, "tree": self.tree, "dirty": True}),
            ("before", {"commit": self.sha, "tree": "d" * 40, "dirty": False}),
            ("command", ["just", "test", "--partition", "hash:1/4"]),
        ):
            changed = copy.deepcopy(self.receipts)
            changed[3]["command_record"][key] = value
            self.write_receipts(changed)
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.verify()

    def test_archive_cannot_be_reused_by_another_revision_or_dirty_checkout(self):
        with self.assertRaises(ValueError):
            archive.load_manifest(self.root, self.sha, "a" * 40, self.output)
        (self.root / "input").write_text("changed\n")
        with self.assertRaises(subprocess.CalledProcessError):
            archive.load_manifest(self.root, self.sha, self.sha, self.output)

    def test_wrong_tree_in_manifest_is_rejected(self):
        archive.write_json(
            self.output / archive.MANIFEST, {**self.manifest, "tree": "b" * 40}
        )
        with self.assertRaisesRegex(ValueError, "identity"):
            self.verify()

    def test_output_cannot_pollute_the_source_checkout(self):
        with self.assertRaises(ValueError):
            archive.external_directory(self.root, self.root / "output")

    def test_corrupt_archive_fails_before_any_discovery_or_execution(self):
        (self.output / archive.ARCHIVE).write_bytes(b"archive")
        archive.write_json(
            self.output / archive.MANIFEST, {**self.manifest, "archive_sha256": "bad"}
        )
        with patch.object(archive, "list_tests") as discovery:
            with self.assertRaisesRegex(ValueError, "archive bytes"):
                archive.run_shard(
                    self.root, self.sha, self.sha, self.output, self.results, 0
                )
            discovery.assert_not_called()

    def test_relocation_requires_exact_helper_set_path_and_bytes(self):
        target = self.output / "target"
        binary = target / "debug/helper"
        binary.parent.mkdir(parents=True)
        binary.write_bytes(b"actual helper")
        helper = {
            "package": "owner",
            "target": "helper",
            "relative_path": "debug/helper",
            "sha256": archive.runtime.file_digest(binary),
        }
        manifest = {**self.manifest, "helpers": [helper]}
        plan = [{"package": "owner", "binaries": ["helper"]}]
        with patch.object(archive.runtime, "binary_plan", return_value=plan):
            relocated = archive.relocated_helpers(manifest, target)
            self.assertEqual(relocated[0]["path"], str(binary))
            for changed in (
                [],
                [helper, helper],
                [{**helper, "target": "other"}],
                [{**helper, "relative_path": "../outside"}],
                [{**helper, "sha256": "different"}],
            ):
                with self.subTest(helpers=changed), self.assertRaises(ValueError):
                    archive.relocated_helpers({**manifest, "helpers": changed}, target)


if __name__ == "__main__":
    unittest.main()
