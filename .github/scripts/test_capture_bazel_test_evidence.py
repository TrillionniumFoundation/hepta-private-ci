import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import capture_bazel_test_evidence as capture


class CaptureBazelTestEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.base = self.root / "configured output with spaces"
        self.runner_temp = self.root / "runner temp"
        self.base.mkdir()
        self.runner_temp.mkdir()
        self.testlogs = (
            self.base
            / "execroot/_main/bazel-out/windows_x86_64_msvc-fastbuild/testlogs"
        )
        self.output = self.runner_temp / "bazel-execution-logs/test-evidence"

    def source(self, relative, content):
        path = self.testlogs / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def run_capture(self):
        return capture.capture(
            self.base,
            self.runner_temp,
            "failure",
            "failure",
            {"GITHUB_SHA": "fixture-source", "GITHUB_JOB": "test-windows-shard"},
        )

    def manifest(self):
        return json.loads((self.output / "manifest.json").read_text())

    def captured(self, source):
        return self.output / "files" / source.relative_to(self.base)

    def test_actual_windows_target_and_all_shard_paths_preserve_exact_bytes(self):
        # These target/path shapes are from the original Bazel 9 execution log.
        memory = self.source(
            "codex-rs/hepta-memory/hepta-memory-unit-tests/test.xml",
            b'<testsuite failures="1"><failure>memory assertion</failure></testsuite>',
        )
        sources = [memory]
        for shard in range(1, 17):
            directory = f"codex-rs/app-server/app-server-all-test/shard_{shard}_of_16"
            sources.append(self.source(directory + "/test.log", b"failure\r\n\xff\0"))
            sources.append(
                self.source(directory + "/test.xml", b'<testsuite failures="1"/>')
            )
        self.assertEqual(self.run_capture(), 0)
        manifest = self.manifest()
        self.assertEqual(len(manifest["files"]), 33)
        self.assertEqual(manifest["build_step_outcome"], "failure")
        self.assertEqual(manifest["classification"], "DIAGNOSTIC_ONLY")
        self.assertEqual(manifest["result_interpretation"], "NOT_PERFORMED")
        self.assertEqual(manifest["current_invocation_membership"], "NOT_ESTABLISHED")
        for source in sources:
            raw = source.read_bytes()
            self.assertEqual(self.captured(source).read_bytes(), raw)
            record = manifest["files"][source.relative_to(self.base).as_posix()]
            self.assertEqual(record["sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(record["bytes"], len(raw))
        self.assertFalse(list(self.output.rglob("*.partial")))

    def test_configurations_and_execroots_cannot_overwrite_each_other(self):
        first = self.source("package/test/test.log", b"first configuration")
        second = (
            self.base
            / "execroot/other workspace/bazel-out/x64_windows-opt/testlogs"
            / "package/test/test.log"
        )
        second.parent.mkdir(parents=True)
        second.write_bytes(b"second configuration")
        self.assertEqual(self.run_capture(), 0)
        self.assertEqual(self.captured(first).read_bytes(), first.read_bytes())
        self.assertEqual(self.captured(second).read_bytes(), second.read_bytes())
        self.assertEqual(len(self.manifest()["testlog_roots"]), 2)

    def test_existing_attempt_files_are_retained_without_claiming_old_run_paths(self):
        sources = []
        for attempt in (1, 2, 3):
            for extension in ("log", "xml"):
                sources.append(
                    self.source(
                        f"package/test/test_attempts/attempt_{attempt}.{extension}",
                        f"attempt {attempt} {extension}".encode(),
                    )
                )
        unrelated = self.source(
            "package/test/test.outputs/payload.bin", b"not a test log"
        )
        self.assertEqual(self.run_capture(), 0)
        self.assertEqual(len(self.manifest()["files"]), 6)
        for source in sources:
            self.assertEqual(self.captured(source).read_bytes(), source.read_bytes())
        self.assertFalse(self.captured(unrelated).exists())

    def test_missing_configured_output_records_failure_without_checkout_fallback(self):
        unrelated = self.root / "bazel-testlogs/package/test/test.log"
        unrelated.parent.mkdir(parents=True)
        unrelated.write_bytes(b"unrelated output")
        self.base.rmdir()
        self.assertEqual(self.run_capture(), 1)
        manifest = self.manifest()
        self.assertEqual(manifest["capture_status"], "INCOMPLETE")
        self.assertEqual(manifest["files"], {})
        self.assertEqual(manifest["errors"], [{"error": "FileNotFoundError"}])
        self.assertEqual(unrelated.read_bytes(), b"unrelated output")

    def test_empty_output_explicitly_reports_absent_diagnostics(self):
        self.assertEqual(self.run_capture(), 1)
        manifest = self.manifest()
        self.assertEqual(manifest["candidate_files"], 0)
        self.assertEqual(
            manifest["errors"], [{"error": "no_existing_test_logs_or_xml"}]
        )

    def test_oversized_log_is_not_truncated_and_other_diagnostics_survive(self):
        large = self.source("package/large/test.log", b"too large")
        small = self.source("package/small/test.xml", b"xml")
        with mock.patch.object(capture, "MAX_FILE_BYTES", 4):
            self.assertEqual(self.run_capture(), 1)
        self.assertFalse(self.captured(large).exists())
        self.assertEqual(large.read_bytes(), b"too large")
        self.assertEqual(self.captured(small).read_bytes(), b"xml")
        self.assertEqual(len(self.manifest()["files"]), 1)
        self.assertIn(
            "diagnostic_byte_limit_no_truncation",
            [row["error"] for row in self.manifest()["errors"]],
        )

    def test_total_diagnostic_limit_is_explicit_and_does_not_publish_partial_files(
        self,
    ):
        first = self.source("package/test/test.log", b"1234")
        second = self.source("package/test/test.xml", b"5678")
        with mock.patch.object(capture, "MAX_TOTAL_BYTES", 5):
            self.assertEqual(self.run_capture(), 1)
        self.assertEqual(self.captured(first).read_bytes(), b"1234")
        self.assertFalse(self.captured(second).exists())
        self.assertEqual(self.manifest()["captured_bytes"], 4)
        self.assertFalse(list(self.output.rglob("*.partial")))

    def test_one_unreadable_file_does_not_discard_other_logs(self):
        good = self.source("package/test/test.log", b"assertion details")
        bad = self.source("package/test/test.xml", b"xml")
        original = capture.copy_log

        def fail_xml(source, *args):
            if source == bad:
                raise PermissionError("fixture denied")
            return original(source, *args)

        with mock.patch.object(capture, "copy_log", side_effect=fail_xml):
            self.assertEqual(self.run_capture(), 1)
        self.assertEqual(self.captured(good).read_bytes(), good.read_bytes())
        self.assertFalse(self.captured(bad).exists())
        self.assertEqual(self.manifest()["errors"][0]["error"], "PermissionError")

    def test_existing_capture_and_execution_log_are_never_overwritten(self):
        logs = self.runner_temp / "bazel-execution-logs"
        logs.mkdir()
        execution = logs / "execution-log-test.zst"
        execution.write_bytes(b"existing execution log")
        self.output.mkdir()
        prior = self.output / "manifest.json"
        prior.write_bytes(b"prior capture")
        with self.assertRaises(FileExistsError):
            self.run_capture()
        self.assertEqual(prior.read_bytes(), b"prior capture")
        self.assertEqual(execution.read_bytes(), b"existing execution log")

    def test_cli_uses_configured_root_without_a_bazel_executable(self):
        source = self.source("package/test/test.log", b"original failure")
        env = {
            **os.environ,
            "BAZEL_OUTPUT_BASE": str(self.base),
            "RUNNER_TEMP": str(self.runner_temp),
            "PATH": "",
            "GITHUB_SHA": "fixture-commit",
            "GITHUB_JOB": "test-windows-shard",
            "GITHUB_RUN_ID": "123",
            "GITHUB_RUN_ATTEMPT": "2",
        }
        result = subprocess.run(
            [
                sys.executable,
                str(Path(capture.__file__)),
                "--build-outcome",
                "failure",
                "--prior-status",
                "failure",
            ],
            env=env,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.captured(source).read_bytes(), b"original failure")
        self.assertEqual(
            self.manifest()["github_context"]["GITHUB_SHA"], "fixture-commit"
        )
        self.assertEqual(self.manifest()["github_context"]["GITHUB_RUN_ATTEMPT"], "2")


if __name__ == "__main__":
    unittest.main()
