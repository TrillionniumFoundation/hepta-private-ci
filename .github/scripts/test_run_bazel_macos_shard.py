#!/usr/bin/env python3
"""Coverage and failure checks for the native macOS Bazel shards."""

import copy
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

import run_bazel_macos_shard as shard


class MacosShardTest(unittest.TestCase):
    def setUp(self):
        # Include ordinary build targets: a test-only partition is insufficient.
        self.targets = sorted(
            [f"//crate{i}:library" for i in range(20)]
            + [f"//crate{i}:integration-test" for i in range(20)]
        )
        self.commit = "a" * 40
        self.target = "aarch64-apple-darwin"
        self.receipts = []
        for index, selected in enumerate(shard.partitions(self.targets, 4), 1):
            temp_root = f"/private/tmp/bz.test{index}"
            self.receipts.append(
                {
                    "commit": self.commit,
                    "target": self.target,
                    "runner": "xcode-27",
                    "shard": index,
                    "shard_count": 4,
                    "baseline": self.targets,
                    "baseline_sha256": shard.roster_digest(self.targets),
                    "selected": selected,
                    "temp_root": temp_root,
                    "command": [
                        "run-bazel-ci.sh",
                        "--print-failed-action-summary",
                        "--print-failed-test-logs",
                        "--",
                        "test",
                        "--skip_incompatible_explicit_targets",
                        "--test_tag_filters=-argument-comment-lint",
                        "--test_verbose_timeout_warnings",
                        f"--build_metadata=COMMIT_SHA={self.commit}",
                        f"--build_metadata=TAG_macos_test_shard={index}",
                        f"--test_env=CODEX_BAZEL_MAC_TEST_TMPDIR={temp_root}",
                        f"--sandbox_writable_path={temp_root}",
                        "--local_test_jobs=4",
                        "--",
                        *selected,
                    ],
                    "build_exit_code": 0,
                    "test_started": True,
                    "exit_code": 0,
                }
            )
            build_command = self.receipts[-1]["command"].copy()
            build_command[build_command.index("test")] = "build"
            build_command.remove("--test_verbose_timeout_warnings")
            self.receipts[-1]["build_command"] = build_command

    def verify(self, receipts):
        return shard.verify_receipts(receipts, self.target, self.commit, 4)

    def test_original_manual_filter_is_exact_and_suites_expand(self):
        rules = shard.parse_rules(b"""<query>
          <rule name="//p:library" class="rust_library" />
          <rule name="//p:manual-prefix" class="rust_test">
            <list name="tags"><string value="manual-review" /></list>
          </rule>
          <rule name="//p:manual" class="rust_test">
            <list name="tags"><string value="manual" /></list>
          </rule>
          <rule name="//p:manual-suite" class="test_suite">
            <list name="tags"><string value="manual" /></list>
          </rule>
          <rule name="//p:suite" class="test_suite" />
        </query>""")
        baseline, tests = shard.effective_roster(
            rules, {"//p:manual-prefix": {}, "//p:explicit-child": {}}
        )
        self.assertEqual(
            baseline, ["//p:explicit-child", "//p:library", "//p:manual-prefix"]
        )
        self.assertEqual(tests, ["//p:explicit-child", "//p:manual-prefix"])

    def test_query_shape_and_duplicate_targets_fail_closed(self):
        for xml in [
            b"<query><source-file name='//p:file'/></query>",
            b"<query><rule name='//p:a' class='x'/><rule name='//p:a' class='x'/></query>",
            b"<html/>",
        ]:
            with self.subTest(xml=xml), self.assertRaises(ValueError):
                shard.parse_rules(xml)

    def test_empty_and_duplicate_rosters_fail_closed(self):
        for targets, count in [
            ([], 4),
            (["//p:a"], 4),
            (self.targets, 0),
            (["//p:a", "//p:a"], 1),
        ]:
            with (
                self.subTest(targets=targets, count=count),
                self.assertRaises(ValueError),
            ):
                shard.partitions(targets, count)

    def test_all_build_and_test_targets_are_owned_once(self):
        result = self.verify(list(reversed(self.receipts)))
        self.assertEqual(result["targets"], 40)
        selected = [
            target for receipt in self.receipts for target in receipt["selected"]
        ]
        self.assertCountEqual(selected, self.targets)
        self.assertEqual(len(selected), len(set(selected)))
        self.assertEqual(
            shard.partitions(list(reversed(self.targets)), 4),
            [receipt["selected"] for receipt in self.receipts],
        )

    def test_missing_and_duplicate_shard_receipts_fail(self):
        cases = [self.receipts[:-1], [*self.receipts[:3], self.receipts[0]]]
        for receipts in cases:
            with self.subTest(receipts=receipts), self.assertRaises(ValueError):
                self.verify(receipts)

    def test_wrong_head_platform_runner_and_shard_identity_fail(self):
        for key, value in [
            ("commit", "b" * 40),
            ("target", "x86_64-apple-darwin"),
            ("runner", "macos-15-intel"),
            ("shard", 0),
            ("shard", 5),
            ("shard_count", 3),
        ]:
            receipts = copy.deepcopy(self.receipts)
            receipts[0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.verify(receipts)

    def test_omitted_build_target_extra_target_and_duplicate_target_fail(self):
        build_target = next(
            target
            for target in self.receipts[0]["selected"]
            if target.endswith(":library")
        )
        for operation in ("drop-build", "extra", "duplicate"):
            receipts = copy.deepcopy(self.receipts)
            selected = receipts[0]["selected"]
            if operation == "drop-build":
                selected.remove(build_target)
            elif operation == "extra":
                selected.append("//unexpected:target")
            else:
                selected.append(selected[0])
            with self.subTest(operation=operation), self.assertRaises(ValueError):
                self.verify(receipts)

    def test_roster_drift_and_executed_target_drift_fail(self):
        for key, value in [
            ("baseline", self.targets[:-1]),
            ("baseline_sha256", "0" * 64),
            ("command", ["run-bazel-ci.sh", "--", "test", "--", "//wrong:target"]),
        ]:
            receipts = copy.deepcopy(self.receipts)
            receipts[0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.verify(receipts)

    def test_failed_cancelled_or_unfinished_shards_fail(self):
        for status in [1, 3, -15, None, False]:
            receipts = copy.deepcopy(self.receipts)
            receipts[0]["exit_code"] = status
            with self.subTest(status=status), self.assertRaises(ValueError):
                self.verify(receipts)

    def test_build_only_or_filtered_execution_cannot_pass(self):
        for operation in (
            "build-only",
            "drop-original-tag-filter",
            "add-test-filter",
            "shorter-timeout",
        ):
            receipts = copy.deepcopy(self.receipts)
            command = receipts[0]["command"]
            if operation == "build-only":
                command[command.index("test")] = "build"
            elif operation == "drop-original-tag-filter":
                command.remove("--test_tag_filters=-argument-comment-lint")
            elif operation == "add-test-filter":
                command.insert(command.index("test") + 1, "--test_filter=one_test")
            else:
                command.insert(command.index("test") + 1, "--test_timeout=1")
            with self.subTest(operation=operation), self.assertRaises(ValueError):
                self.verify(receipts)

    def test_missing_failed_or_unfinished_build_phase_cannot_pass(self):
        for status in [1, 3, -15, None, False]:
            receipts = copy.deepcopy(self.receipts)
            receipts[0]["build_exit_code"] = status
            with self.subTest(status=status), self.assertRaises(ValueError):
                self.verify(receipts)
        for field in ["build_command", "build_exit_code", "test_started"]:
            receipts = copy.deepcopy(self.receipts)
            del receipts[0][field]
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.verify(receipts)
        receipts = copy.deepcopy(self.receipts)
        receipts[0]["test_started"] = False
        with self.assertRaises(ValueError):
            self.verify(receipts)

    def test_build_phase_must_cover_the_same_complete_shard(self):
        receipts = copy.deepcopy(self.receipts)
        command = receipts[0]["build_command"]
        build_target = next(
            target for target in receipts[0]["selected"] if target.endswith(":library")
        )
        command.remove(build_target)
        with self.assertRaises(ValueError):
            self.verify(receipts)

    def run_fake_shard(self, build_status, test_status):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository = root / "repo"
            repository.mkdir()
            directory = root / "receipt"
            plan = {
                "baseline": self.targets,
                "baseline_sha256": shard.roster_digest(self.targets),
                "shards": shard.partitions(self.targets, 4),
            }
            calls = []

            def execute(command, cwd, check):
                self.assertEqual(cwd, repository)
                self.assertFalse(check)
                current = json.loads((directory / "receipt.json").read_text())
                phase = command[command.index("--") + 1]
                calls.append(phase)
                self.assertEqual(
                    command[command.index("--", 4) + 1 :], plan["shards"][0]
                )
                if phase == "build":
                    self.assertNotIn("--test_verbose_timeout_warnings", command)
                    self.assertEqual(calls, ["build"])
                    self.assertFalse(current["test_started"])
                    self.assertIsNone(current["exit_code"])
                    return subprocess.CompletedProcess(command, build_status)
                self.assertIn("--test_verbose_timeout_warnings", command)
                self.assertEqual(calls, ["build", "test"])
                self.assertEqual(current["build_exit_code"], 0)
                self.assertTrue(current["test_started"])
                return subprocess.CompletedProcess(command, test_status)

            with (
                mock.patch.object(shard.platform, "system", return_value="Darwin"),
                mock.patch.object(shard.platform, "machine", return_value="arm64"),
                mock.patch.object(
                    shard.subprocess, "check_output", return_value=self.commit + "\n"
                ),
                mock.patch.object(shard, "disk_usage"),
                mock.patch.object(shard, "make_plan", return_value=plan),
                mock.patch.object(
                    shard.tempfile,
                    "mkdtemp",
                    return_value="/private/tmp/bz.test-phases",
                ),
                mock.patch.object(shard.subprocess, "run", side_effect=execute),
                redirect_stdout(io.StringIO()),
            ):
                status = shard.run_shard(
                    repository, directory, self.target, self.commit, 1, 4
                )
            receipt = json.loads((directory / "receipt.json").read_text())
            return status, calls, receipt

    def test_run_finishes_complete_build_before_test_and_keeps_test_failure(self):
        for test_status in [0, 3]:
            with self.subTest(test_status=test_status):
                status, calls, receipt = self.run_fake_shard(0, test_status)
                self.assertEqual(calls, ["build", "test"])
                self.assertEqual(status, test_status)
                self.assertEqual(receipt["build_exit_code"], 0)
                self.assertTrue(receipt["test_started"])
                self.assertEqual(receipt["exit_code"], test_status)

    def test_failed_build_never_starts_or_claims_to_finish_tests(self):
        status, calls, receipt = self.run_fake_shard(7, 0)
        self.assertEqual(status, 7)
        self.assertEqual(calls, ["build"])
        self.assertEqual(receipt["build_exit_code"], 7)
        self.assertFalse(receipt["test_started"])
        self.assertIsNone(receipt["exit_code"])

    def test_fewer_than_four_shards_cannot_pass(self):
        with self.assertRaises(ValueError):
            shard.verify_receipts(self.receipts[:3], self.target, self.commit, 3)


if __name__ == "__main__":
    unittest.main()
