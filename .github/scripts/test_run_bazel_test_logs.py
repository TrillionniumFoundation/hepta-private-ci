import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import tempfile
import unittest
from unittest.mock import patch

import capture_bazel_test_logs as capture


class CaptureBazelTestLogsTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="Bazel evidence ")
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.root = self.base / "test logs"
        self.root.mkdir()
        self.artifacts = self.base / "artifacts"
        self.artifacts.mkdir()

    def target(self, name="one", log=b"assertion failed\r\n", xml=b"<testsuite/>\n"):
        directory = self.root / name
        directory.mkdir()
        (directory / "test.log").write_bytes(log)
        (directory / "test.xml").write_bytes(xml)
        return (f"//fake:{name}", str(directory / "test.log"))

    def collect(self, *requests):
        fields = [str(self.root), *(field for pair in requests for field in pair)]
        raw = b"\0".join(os.fsencode(field) for field in fields) + b"\0"
        output = capture.capture(raw, self.artifacts)
        return output, json.loads((output / "manifest.json").read_text())

    def test_preserves_complete_bytes_and_reports_missing_xml(self):
        pair = self.target(log=b"\xef\xbb\xbfassertion\r\n\xff")
        output, manifest = self.collect(pair)
        records = manifest["targets"][0]["files"]
        self.assertTrue(manifest["complete_requested_test_logs"])
        for record in records:
            data = Path(record["requested_path"]).read_bytes()
            self.assertEqual((output / record["saved_as"]).read_bytes(), data)
            self.assertEqual(
                record["sha256_stored_bytes"], hashlib.sha256(data).hexdigest()
            )
            self.assertEqual(record["source_offset"], 0)
        Path(pair[1]).with_name("test.xml").unlink()
        _, manifest = self.collect(pair)
        self.assertEqual(manifest["targets"][0]["files"][1]["status"], "missing")
        self.assertFalse(manifest["complete_requested_test_logs"])

    def test_rejects_external_and_non_regular_paths(self):
        outside = self.base / "test.log"
        outside.write_bytes(b"outside secret")
        _, manifest = self.collect(("//fake:external", str(outside)))
        self.assertEqual(
            manifest["targets"][0]["files"][0]["status"], "outside_testlogs"
        )
        directory = self.root / "test.log"
        directory.mkdir()
        _, manifest = self.collect(("//fake:directory", str(directory)))
        self.assertEqual(manifest["targets"][0]["files"][0]["status"], "not_regular")
        self.assertEqual(manifest["stored_file_count"], 0)

    @unittest.skipIf(os.name == "nt", "symlink creation requires Windows privilege")
    def test_canonical_root_allows_alias_but_rejects_escaping_symlink(self):
        pair = self.target()
        alias = self.base / "bazel-testlogs"
        alias.symlink_to(self.root, target_is_directory=True)
        self.root = alias
        _, manifest = self.collect(pair)
        self.assertTrue(manifest["complete_requested_test_logs"])
        source = Path(pair[1])
        source.unlink()
        outside = self.base / "private.log"
        outside.write_bytes(b"must not be copied")
        source.symlink_to(outside)
        _, manifest = self.collect(pair)
        self.assertEqual(
            manifest["targets"][0]["files"][0]["status"], "outside_testlogs"
        )

    @unittest.skipIf(os.name == "nt", "symlink creation requires Windows privilege")
    def test_parent_exchange_after_resolve_cannot_copy_external_marker(self):
        _, source_name = self.target(log=b"inside marker")
        source = Path(source_name)
        outside = self.base / "outside"
        outside.mkdir()
        (outside / "test.log").write_bytes(b"external marker must not be retained")
        original_stat = Path.stat
        swapped = False

        def replace_parent(path, *args, **kwargs):
            nonlocal swapped
            if path == source and not swapped:
                swapped = True
                source.parent.rename(self.root / "original-target")
                source.parent.symlink_to(outside, target_is_directory=True)
            return original_stat(path, *args, **kwargs)

        destination = self.artifacts / "retained"
        budget = {"files": 0, "bytes": 0}
        with patch.object(Path, "stat", replace_parent):
            record = capture.retain(source, self.root, destination, budget)
        self.assertTrue(swapped)
        self.assertNotEqual(record["status"], "retained")
        self.assertFalse(destination.exists())
        self.assertEqual(budget, {"files": 0, "bytes": 0})

    def test_windows_handle_path_requires_containment_and_verifiable_api_result(self):
        self.assertEqual(
            capture.windows_path(r"\\?\UNC\server\share\logs\test.log"),
            PureWindowsPath(r"\\server\share\logs\test.log"),
        )
        inside = capture.windows_path(r"\\?\C:\logs\target\test.log")
        with patch.object(capture, "windows_handle_path", return_value=inside):
            capture.verify_windows_handle(123, r"c:\LOGS")
        for path in (r"C:\logs-other\test.log", r"C:\logs\..\outside\test.log"):
            with (
                self.subTest(path=path),
                patch.object(
                    capture, "windows_handle_path", return_value=PureWindowsPath(path)
                ),
                self.assertRaises(OSError),
            ):
                capture.verify_windows_handle(123, r"C:\logs")
        with (
            patch.object(
                capture, "windows_handle_path", side_effect=OSError("API denied")
            ),
            self.assertRaisesRegex(OSError, "API denied"),
        ):
            capture.verify_windows_handle(123, r"C:\logs")

    def test_per_file_and_total_caps_keep_truthful_tails(self):
        pair = self.target(log=b"0123456789", xml=b"abcdefghijkl")
        with (
            patch.object(capture, "MAX_FILE_BYTES", 8),
            patch.object(capture, "MAX_TOTAL_BYTES", 10),
        ):
            output, manifest = self.collect(pair)
        log, xml = manifest["targets"][0]["files"]
        self.assertEqual((output / log["saved_as"]).read_bytes(), b"23456789")
        self.assertEqual((output / xml["saved_as"]).read_bytes(), b"kl")
        self.assertEqual([log["source_offset"], xml["source_offset"]], [2, 10])
        self.assertTrue(
            all(
                record["truncated"] and record["saved_as"].endswith(".tail")
                for record in (log, xml)
            )
        )
        self.assertEqual(manifest["stored_file_bytes"], 10)
        self.assertFalse(manifest["complete_requested_test_logs"])

    def test_target_file_and_exhausted_total_limits_are_explicit(self):
        pairs = [self.target(str(index)) for index in range(3)]
        with (
            patch.object(capture, "MAX_TARGETS", 2),
            patch.object(capture, "MAX_FILES", 3),
        ):
            _, manifest = self.collect(*pairs)
        self.assertEqual(manifest["requested_target_count"], 3)
        self.assertEqual(manifest["omitted_target_count"], 1)
        self.assertEqual(manifest["stored_file_count"], 3)
        self.assertEqual(
            manifest["targets"][1]["files"][1]["status"], "file_count_limit"
        )
        with patch.object(capture, "MAX_TOTAL_BYTES", 1):
            _, manifest = self.collect(*pairs)
        self.assertEqual(
            manifest["targets"][0]["files"][1]["status"], "total_byte_limit"
        )
        self.assertEqual(manifest["stored_file_bytes"], 1)

    def test_partial_write_still_consumes_budget_and_is_not_complete(self):
        pair = self.target(log=b"0123456789", xml=b"abcdefghijkl")
        write_bytes = Path.write_bytes

        def interrupted_write(path, data):
            if path.name == "000-test.log.tail":
                write_bytes(path, data[:3])
                raise OSError("simulated full disk")
            return write_bytes(path, data)

        with (
            patch.object(capture, "MAX_FILE_BYTES", 8),
            patch.object(capture, "MAX_TOTAL_BYTES", 10),
            patch.object(Path, "write_bytes", interrupted_write),
        ):
            _, manifest = self.collect(pair)
        log, xml = manifest["targets"][0]["files"]
        self.assertEqual(log["status"], "write_failed")
        self.assertEqual(xml["stored_bytes"], 2)
        self.assertEqual(manifest["byte_budget_used"], 10)
        self.assertEqual(manifest["stored_file_bytes"], 5)
        self.assertFalse(manifest["complete_requested_test_logs"])

    def test_missing_root_and_empty_target_set_are_not_complete(self):
        _, manifest = self.collect()
        self.assertFalse(manifest["complete_requested_test_logs"])
        self.root = self.base / "missing root"
        _, manifest = self.collect(("//fake:missing", str(self.root / "test.log")))
        self.assertIn("root_error", manifest)
        self.assertEqual(manifest["stored_file_count"], 0)
        self.assertFalse(manifest["complete_requested_test_logs"])

    def test_rejects_malformed_or_unbounded_request(self):
        for raw in (
            b"no terminator",
            b"\0",
            b"root\0orphan\0",
            b"x" * (capture.MAX_REQUEST_BYTES + 1),
        ):
            with self.subTest(size=len(raw)), self.assertRaises(ValueError):
                capture.capture(raw, self.artifacts)
        self.assertEqual(list(self.artifacts.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
