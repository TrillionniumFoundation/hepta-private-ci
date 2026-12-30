"""Filesystem regression checks for the collected archive verifier."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from verify_archive import verify_archive


def archive_bytes(value, manifest_value=None):
    payload = json.dumps({"fixture": value}).encode()
    declared = payload if manifest_value is None else manifest_value
    manifest = {"capture/TRACE.json": {
        "bytes": len(declared),
        "sha256": hashlib.sha256(declared).hexdigest(),
    }}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in (
            ("capture/TRACE.json", payload),
            ("OUTPUT_MANIFEST.json", json.dumps(manifest).encode()),
        ):
            archive.writestr(zipfile.ZipInfo(name, (2000, 1, 1, 0, 0, 0)), data)
    return buffer.getvalue(), payload


class ReplacedAfterRead:
    """Replace the real path after its verified byte snapshot is returned."""

    def __init__(self, path, replacement):
        self.path = path
        self.replacement = replacement

    def __fspath__(self):
        return str(self.path)

    def read_bytes(self):
        snapshot = self.path.read_bytes()
        self.path.write_bytes(self.replacement)
        return snapshot


class ArchiveSnapshotTests(unittest.TestCase):
    def test_extraction_uses_the_verified_bytes_after_path_replacement(self):
        original, payload = archive_bytes("original")
        replacement, _ = archive_bytes("replacement")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "trace.zip"
            output = root / "out"
            path.write_bytes(original)
            result = verify_archive(
                ReplacedAfterRead(path, replacement),
                output,
                hashlib.sha256(original).hexdigest(),
            )
            self.assertEqual(path.read_bytes(), replacement)
            self.assertEqual((output / "capture/TRACE.json").read_bytes(), payload)
            self.assertEqual(result["archive_bytes"], len(original))
            self.assertEqual(result["archive_sha256"], hashlib.sha256(original).hexdigest())
            self.assertEqual(result["trace"]["sha256"], hashlib.sha256(payload).hexdigest())

    def test_wrong_external_pin_creates_no_output(self):
        original, _ = archive_bytes("original")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "trace.zip"
            path.write_bytes(original)
            with self.assertRaisesRegex(ValueError, "original archive identity mismatch"):
                verify_archive(path, root / "out", "0" * 64)
            self.assertFalse((root / "out").exists())

    def test_corrupt_manifest_creates_no_output(self):
        original, _ = archive_bytes("original", b"different bytes")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "trace.zip"
            path.write_bytes(original)
            with self.assertRaisesRegex(ValueError, "manifest mismatch: capture/TRACE.json"):
                verify_archive(path, root / "out", hashlib.sha256(original).hexdigest())
            self.assertFalse((root / "out").exists())

    def test_existing_output_is_not_overwritten(self):
        original, _ = archive_bytes("original")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "trace.zip"
            path.write_bytes(original)
            output = root / "out"
            output.mkdir()
            sentinel = output / "sentinel"
            sentinel.write_bytes(b"retained")
            with self.assertRaises(FileExistsError):
                verify_archive(path, output, hashlib.sha256(original).hexdigest())
            self.assertEqual(list(output.iterdir()), [sentinel])
            self.assertEqual(sentinel.read_bytes(), b"retained")


if __name__ == "__main__":
    unittest.main()
