"""Filesystem/recovery controls; synthetic bytes are not checkpoint experiments."""
import hashlib
import tempfile
import unittest
import warnings
from unittest.mock import patch
from pathlib import Path
import zipfile
from recover_inputs import bind_members, checked_zip, recover, safe_name

class RecoveryTests(unittest.TestCase):
    def bundle(self, root, members):
        path = root / "archive.zip"
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(path, "w") as bundle:
                for name, data in members:
                    bundle.writestr(name, data)
        data = path.read_bytes()
        return path, {"archive": {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()},
            "protocol": {"sha256": "test"}, "files": [{"path": "models/a.bin", "bytes": 3,
                "sha256": hashlib.sha256(b"abc").hexdigest()}]}

    def test_owned_success_and_repeated_output_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive, profile = self.bundle(root, [("prefix/models/a.bin", b"abc")])
            with checked_zip(archive, profile, {}) as z:
                bound = bind_members(z, profile, "test")
            output = root / "output"
            recover(archive, profile, "test", bound, output)
            before = {str(p.relative_to(output)): p.read_bytes() for p in output.rglob("*") if p.is_file()}
            with self.assertRaises(FileExistsError):
                recover(archive, profile, "test", bound, output)
            after = {str(p.relative_to(output)): p.read_bytes() for p in output.rglob("*") if p.is_file()}
            self.assertEqual(before, after)

    def test_ambiguous_suffix_duplicate_and_traversal_reject(self):
        cases = [[("one/models/a.bin", b"abc"), ("two/models/a.bin", b"abc")],
                 [("models/a.bin", b"abc"), ("models/a.bin", b"abc")],
                 [("../models/a.bin", b"abc")]]
        for members in cases:
            with self.subTest(members=members), tempfile.TemporaryDirectory() as directory:
                archive, profile = self.bundle(Path(directory), members)
                with self.assertRaises(ValueError):
                    with checked_zip(archive, profile, {}) as z:
                        bind_members(z, profile, "test")

    def test_archive_and_member_tamper_reject(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive, profile = self.bundle(root, [("models/a.bin", b"xyz")])
            with checked_zip(archive, profile, {}) as z:
                bound = bind_members(z, profile, "test")
            output = root / "output"
            with self.assertRaises(ValueError):
                recover(archive, profile, "test", bound, output)
            self.assertFalse((output / "models/a.bin").exists())
            self.assertTrue((output / "RECOVERY_FAILURE.json").exists())
            archive.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                with checked_zip(archive, profile, {}) as z:
                    pass

    def test_failure_record_error_does_not_mask_content_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive, profile = self.bundle(root, [("models/a.bin", b"xyz")])
            with checked_zip(archive, profile, {}) as z:
                bound = bind_members(z, profile, "test")
            with patch("recover_inputs.create_json", side_effect=OSError("record unavailable")):
                with self.assertRaisesRegex(ValueError, "member content mismatch"):
                    recover(archive, profile, "test", bound, root / "output")

    def test_noncanonical_names_reject(self):
        for name in ("", "/a", "a/../b", "a//b", "C:/a", "a\\b"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                safe_name(name)

if __name__ == "__main__":
    unittest.main()
