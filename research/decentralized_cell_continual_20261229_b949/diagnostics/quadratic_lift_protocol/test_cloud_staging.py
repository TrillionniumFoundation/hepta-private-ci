"""Local archive checks on the actual entry; no remote execution or model load."""
import hashlib
import io
from pathlib import Path
import tarfile
import tempfile
import unittest

from cloud_entry import unpack


class PrivateStagingControls(unittest.TestCase):
    def archive(self, root, name):
        path = root / "fixture.tar.gz"
        with tarfile.open(path, "w:gz") as archive:
            info = tarfile.TarInfo(name)
            info.size = 7
            archive.addfile(info, io.BytesIO(b"fixture"))
        raw = path.read_bytes()
        return path, len(raw), hashlib.sha256(raw).hexdigest()

    def test_exact_member_and_hash_rejects_changed_archive(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
            root = Path(directory)
            path, size, sha = self.archive(root, "repo/task/control.txt")
            receipt = unpack(path, size, sha, root / "output", 1)
            self.assertEqual((root / "output/repo/task/control.txt").read_bytes(), b"fixture")
            self.assertEqual(receipt["expanded_bytes"], 7)
            with self.assertRaisesRegex(ValueError, "byte/hash mismatch"):
                unpack(path, size, "0"*64, root / "unwritten", 1)
            self.assertFalse((root / "unwritten").exists())

    def test_path_escape_rejects_before_write(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
            root = Path(directory)
            path, size, sha = self.archive(root, "../escaped")
            with self.assertRaisesRegex(ValueError, "invalid private archive"):
                unpack(path, size, sha, root / "output", 1)
            self.assertFalse((root / "escaped").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
