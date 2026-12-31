#!/usr/bin/env python3
"""Failure-injection checks for the bounded Linux CI diagnostic channel."""

import contextlib
import errno
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import hepta_native_diagnostics as diagnostics


class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.env = {
            "RUNNER_TEMP": str(self.root),
            "HIA_CONSUMER_MODE": "native",
            "GITHUB_RUN_ID": "12",
            "GITHUB_RUN_ATTEMPT": "3",
            "GITHUB_SHA": "a" * 40,
        }
        self.owners = self.root / "hia-native-native-12-3"
        self.output = self.root / "hia-native-diagnostics-native-12-3"

    def source(self, name, raw):
        path = self.owners / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        return path

    def test_child_failure_and_genuinely_empty_stdout_have_exact_records(self):
        inputs = {
            "summary.json": b'{"passed":false}',
            "logs/intuition_profile_encoding-abi.stdout": b"",
            "reports/intuition_profile_encoding.originals/native-f0.stderr": b"MemoryError\n",
            "reports/intuition_profile_encoding.originals/native-f0.started.json": b'{"wall_seconds":60}',
            "reports/intuition_profile_encoding.originals/native-f0.completed.json": b'{"returncode":1}',
            "reports/intuition_profile_encoding.originals/f0.json": b'{"passed":false}',
        }
        for name, raw in inputs.items():
            self.source(name, raw)
        report = diagnostics.collect(self.env)
        rows = {row["path"]: row for row in report["files"]}
        self.assertEqual(len(rows), len(inputs))
        for name, raw in inputs.items():
            relative = "hia-native-native-12-3/" + name
            self.assertEqual(
                rows[relative],
                {
                    "path": relative,
                    "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "copy": "files/" + relative,
                },
            )
            self.assertEqual((self.output / rows[relative]["copy"]).read_bytes(), raw)
            self.assertEqual((self.owners / name).read_bytes(), raw)
        self.assertEqual(
            report, json.loads((self.output / "manifest.json").read_bytes())
        )
        self.assertEqual(report["copied_bytes"], sum(map(len, inputs.values())))
        self.assertFalse(report["complete_qualification_evidence"])

    def test_partial_write_does_not_publish_or_replace_destination(self):
        destination = self.root / "copy"
        original_write = os.write
        for existing in (None, b"previous complete evidence"):
            with self.subTest(existing=existing):
                if existing is not None:
                    destination.write_bytes(existing)
                calls = 0

                def failing_write(descriptor, raw):
                    nonlocal calls
                    calls += 1
                    if calls == 1:
                        return original_write(descriptor, raw[:3])
                    raise OSError(errno.ENOSPC, "injected full volume")

                with mock.patch.object(
                    diagnostics.os, "write", side_effect=failing_write
                ):
                    with self.assertRaises(OSError):
                        diagnostics.atomic_write(destination, b"complete new evidence")
                self.assertEqual(
                    destination.read_bytes() if destination.exists() else None, existing
                )
                self.assertEqual(list(self.root.glob(".diagnostic-*")), [])

    def test_copy_failure_is_reported_without_a_false_copy_identity(self):
        source = self.source("logs/failed.stderr", b"original failure is retained")
        original = diagnostics.atomic_write

        def fail_copy(path, raw):
            if path.name == "failed.stderr":
                raise OSError(errno.EDQUOT, "injected quota")
            original(path, raw)

        with mock.patch.object(diagnostics, "atomic_write", side_effect=fail_copy):
            report = diagnostics.collect(self.env)
        self.assertEqual(
            report["files"],
            [
                {
                    "path": "hia-native-native-12-3/logs/failed.stderr",
                    "bytes": source.stat().st_size,
                    "omitted": "OSError",
                    "errno": errno.EDQUOT,
                }
            ],
        )
        self.assertEqual(report["copied_bytes"], 0)
        self.assertFalse(
            (self.output / "files/hia-native-native-12-3/logs/failed.stderr").exists()
        )
        self.assertEqual(source.read_bytes(), b"original failure is retained")

    def test_manifest_failure_emits_the_actual_bounded_manifest_to_job_log(self):
        self.source("summary.json", b"{}")
        original = diagnostics.atomic_write

        def fail_manifest(path, raw):
            if path.name == "manifest.json":
                raise OSError(errno.ENOSPC, "injected manifest failure")
            original(path, raw)

        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.object(diagnostics, "atomic_write", side_effect=fail_manifest):
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                with self.assertRaises(OSError):
                    diagnostics.collect(self.env)
        report = json.loads(stdout.getvalue())
        self.assertEqual(report["copied_bytes"], 2)
        self.assertEqual(len(report["files"]), 1)
        self.assertLessEqual(
            len(stdout.getvalue().encode()), diagnostics.MANIFEST_LIMIT
        )
        self.assertFalse((self.output / "manifest.json").exists())
        self.assertIn("publication failed", stderr.getvalue())

    def test_file_total_and_entry_limits_still_reject_excess_inputs(self):
        for name, raw in (
            ("a.stderr", b"1234"),
            ("b.stderr", b"12345"),
            ("c.stderr", b"123"),
        ):
            self.source("logs/" + name, raw)
        with mock.patch.multiple(
            diagnostics, FILE_LIMIT=4, TOTAL_LIMIT=6, ENTRY_LIMIT=3
        ):
            report = diagnostics.collect(self.env)
        self.assertEqual(report["copied_bytes"], 4)
        self.assertEqual(
            [row.get("omitted") for row in report["files"]],
            [None, "file or total byte limit", "file or total byte limit"],
        )
        self.assertTrue(report["entry_limit_reached"])

    def test_symlink_and_fifo_are_omitted_without_reading_targets(self):
        target = self.source("secret", b"outside the diagnostic patterns")
        logs = self.owners / "logs"
        logs.mkdir()
        (logs / "alias.stderr").symlink_to(target)
        os.mkfifo(logs / "pipe.stderr")
        report = diagnostics.collect(self.env)
        self.assertEqual(
            [row["omitted"] for row in report["files"]],
            ["symbolic link", "not a regular file"],
        )
        self.assertEqual(report["copied_bytes"], 0)

    def test_output_directory_enospc_emits_manifest_without_publishing_files(self):
        source = self.source("logs/prepare.stderr", b"original failure is retained")
        real_mkdir = Path.mkdir

        def fail_output(path, *args, **kwargs):
            if path == self.output:
                raise OSError(
                    errno.ENOSPC, "injected output directory allocation failure"
                )
            return real_mkdir(path, *args, **kwargs)

        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.object(Path, "mkdir", new=fail_output):
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                with self.assertRaises(OSError) as raised:
                    diagnostics.collect(self.env)
        report = json.loads(stdout.getvalue())
        self.assertEqual(raised.exception.errno, errno.ENOSPC)
        self.assertEqual(report["output_directory_error"]["errno"], errno.ENOSPC)
        self.assertEqual(
            report["files"],
            [
                {
                    "path": "hia-native-native-12-3/logs/prepare.stderr",
                    "bytes": source.stat().st_size,
                    "omitted": "output directory unavailable",
                    "errno": errno.ENOSPC,
                }
            ],
        )
        self.assertEqual(report["copied_bytes"], 0)
        self.assertFalse(self.output.exists())
        self.assertEqual(source.read_bytes(), b"original failure is retained")
        self.assertLessEqual(
            len(stdout.getvalue().encode()), diagnostics.MANIFEST_LIMIT
        )
        self.assertIn("output directory unavailable", stderr.getvalue())

    def test_existing_output_directory_is_never_modified(self):
        self.source("logs/failed.stderr", b"new original failure")
        previous = self.output / "files/hia-native-native-12-3/logs/failed.stderr"
        previous.parent.mkdir(parents=True)
        previous.write_bytes(b"previous complete diagnostic copy")
        (self.output / "manifest.json").write_bytes(b"previous manifest is retained")
        before = {
            str(path.relative_to(self.output)): path.read_bytes()
            for path in self.output.rglob("*")
            if path.is_file()
        }
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            with self.assertRaises(FileExistsError):
                diagnostics.collect(self.env)
        report = json.loads(stdout.getvalue())
        self.assertEqual(report["output_directory_error"]["errno"], errno.EEXIST)
        self.assertEqual(report["copied_bytes"], 0)
        after = {
            str(path.relative_to(self.output)): path.read_bytes()
            for path in self.output.rglob("*")
            if path.is_file()
        }
        self.assertEqual(after, before)
        self.assertEqual(
            (self.owners / "logs/failed.stderr").read_bytes(), b"new original failure"
        )
        self.assertLessEqual(
            len(stdout.getvalue().encode()), diagnostics.MANIFEST_LIMIT
        )

    def test_real_reserved_blocks_are_released_before_diagnostic_copy(self):
        self.source("summary.json", b'{"passed":false}')
        with mock.patch.object(diagnostics, "RESERVE_BYTES", 1024**2):
            record = diagnostics.reserve_space(self.env)
            payload = self.root / "hia-diagnostics-reserve-native-12-3/payload"
            self.assertGreaterEqual(payload.stat().st_blocks * 512, 1024**2)
            original = diagnostics.atomic_write

            def observe_release(path, raw):
                self.assertTrue(payload.exists())
                self.assertEqual(payload.stat().st_size, 0)
                original(path, raw)

            with mock.patch.object(
                diagnostics, "atomic_write", side_effect=observe_release
            ):
                report = diagnostics.collect(self.env)
        self.assertEqual(
            report["disk_reserve"],
            {
                **record,
                "status": "released",
                "allocated_bytes_before": record["allocated_bytes"],
                "allocated_bytes_after": payload.stat().st_blocks * 512,
                "payload_bytes_after": 0,
            },
        )
        self.assertEqual(report["copied_bytes"], 16)

    def test_path_replacement_after_final_check_cannot_remove_or_truncate_other_file(
        self,
    ):
        with mock.patch.object(diagnostics, "RESERVE_BYTES", 1024**2):
            record = diagnostics.reserve_space(self.env)
            directory = self.root / "hia-diagnostics-reserve-native-12-3"
            payload = directory / "payload"
            original = directory / "original-payload"
            real_lstat = Path.lstat
            replaced = False

            def replace_after_check(path, *args, **kwargs):
                nonlocal replaced
                info = real_lstat(path, *args, **kwargs)
                if path == payload and not replaced:
                    replaced = True
                    payload.rename(original)
                    payload.write_bytes(b"unrelated replacement must survive unchanged")
                return info

            with mock.patch.object(Path, "lstat", new=replace_after_check):
                released = diagnostics.release_reserve(self.root, "native-12-3")
        self.assertTrue(replaced)
        self.assertEqual(
            payload.read_bytes(), b"unrelated replacement must survive unchanged"
        )
        self.assertEqual(original.stat().st_ino, record["inode"])
        self.assertEqual(original.stat().st_size, 0)
        self.assertEqual(released["allocated_bytes_before"], record["allocated_bytes"])
        self.assertEqual(
            released["allocated_bytes_after"], original.stat().st_blocks * 512
        )
        self.assertEqual(released["payload_bytes_after"], 0)
        self.assertEqual(released["status"], "released")

    def test_changed_reserve_or_extra_link_is_never_deleted(self):
        with mock.patch.object(diagnostics, "RESERVE_BYTES", 1024**2):
            diagnostics.reserve_space(self.env)
            directory = self.root / "hia-diagnostics-reserve-native-12-3"
            payload = directory / "payload"
            other = directory / "other-link"
            os.link(payload, other)
            with self.assertRaises(ValueError):
                diagnostics.release_reserve(self.root, "native-12-3")
            self.assertTrue(payload.exists())
            other.unlink()
            original = directory / "original-payload"
            payload.rename(original)
            payload.write_bytes(b"a different file")
            with self.assertRaises(ValueError):
                diagnostics.release_reserve(self.root, "native-12-3")
            self.assertEqual(payload.read_bytes(), b"a different file")
            self.assertEqual(original.stat().st_size, 1024**2)

    def test_missing_reserve_still_collects_an_early_failure(self):
        self.source("logs/prepare.stderr", b"prepare did not reach reservation")
        report = diagnostics.collect(self.env)
        self.assertEqual(report["disk_reserve"], {"status": "absent"})
        self.assertEqual(len(report["files"]), 1)

    def test_nonregular_identity_cannot_block_collection_or_delete_payload(self):
        self.source("logs/failed.stderr", b"retained failure")
        with mock.patch.object(diagnostics, "RESERVE_BYTES", 1024**2):
            diagnostics.reserve_space(self.env)
            directory = self.root / "hia-diagnostics-reserve-native-12-3"
            (directory / "identity.json").unlink()
            os.mkfifo(directory / "identity.json")
            report = diagnostics.collect(self.env)
        self.assertEqual(report["disk_reserve"]["status"], "failed")
        self.assertEqual(len(report["files"]), 1)
        self.assertTrue((directory / "payload").exists())

    def test_nonobject_identity_cannot_block_collection_or_delete_payload(self):
        self.source("logs/failed.stderr", b"retained failure")
        with mock.patch.object(diagnostics, "RESERVE_BYTES", 1024**2):
            diagnostics.reserve_space(self.env)
            directory = self.root / "hia-diagnostics-reserve-native-12-3"
            (directory / "identity.json").write_text("[]")
            report = diagnostics.collect(self.env)
        self.assertEqual(report["disk_reserve"]["status"], "failed")
        self.assertEqual(len(report["files"]), 1)
        self.assertTrue((directory / "payload").exists())


if __name__ == "__main__":
    unittest.main()
