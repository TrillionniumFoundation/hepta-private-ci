"""I/O failure controls for preparation; these do not qualify the NDU producer."""

import hashlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import prepare_ndu_original_archives as preparation


class Response(io.BytesIO):
    def __init__(self, raw, *, status=200, url=None, encoding="identity"):
        super().__init__(raw)
        self.status = status
        self.url = url or "https://static.crates.io/crates/sha2/sha2-0.10.9.crate"
        self.headers = {"Content-Encoding": encoding}

    def geturl(self):
        return self.url


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="ndu-archive-prepare-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.raw = b"bounded input used only for the download I/O controls"
        self.package = {
            "name": "sha2",
            "version": "0.10.9",
            "archive": {"bytes": len(self.raw), "sha256": hashlib.sha256(self.raw).hexdigest()},
        }

    def test_download_writes_only_the_verified_complete_bytes(self):
        path = self.root / "archive"
        with patch.object(preparation.urllib.request, "urlopen",
                          return_value=Response(self.raw)) as opened:
            url = preparation.download_archive(self.package, path)
        self.assertEqual(path.read_bytes(), self.raw)
        self.assertEqual(url, "https://static.crates.io/crates/sha2/sha2-0.10.9.crate")
        self.assertEqual(opened.call_count, 1)
        self.assertEqual(opened.call_args.kwargs["timeout"], 30)

    def test_short_long_and_same_length_changed_bytes_are_not_written(self):
        for raw in (self.raw[:-1], self.raw + b"x", b"x" + self.raw[1:]):
            with self.subTest(raw=raw):
                path = self.root / "rejected"
                with patch.object(preparation.urllib.request, "urlopen",
                                  return_value=Response(raw)):
                    with self.assertRaisesRegex(ValueError, "lock checksum or length"):
                        preparation.download_archive(self.package, path)
                self.assertFalse(path.exists())

    def test_partial_redirected_and_encoded_responses_are_not_written(self):
        for options in ({"status": 206}, {"url": "https://example.invalid/other"},
                        {"encoding": "gzip"}):
            with self.subTest(options=options):
                path = self.root / "rejected"
                with patch.object(preparation.urllib.request, "urlopen",
                                  return_value=Response(self.raw, **options)):
                    with self.assertRaisesRegex(ValueError, "HTTP response or final URL"):
                        preparation.download_archive(self.package, path)
                self.assertFalse(path.exists())

    def test_network_failure_is_not_replaced_with_other_archive_data(self):
        path = self.root / "rejected"
        with patch.object(preparation.urllib.request, "urlopen",
                          side_effect=OSError("controlled network failure")):
            with self.assertRaisesRegex(OSError, "controlled network failure"):
                preparation.download_archive(self.package, path)
        self.assertFalse(path.exists())

    def test_bad_existing_original_cache_entry_stops_before_network(self):
        cache = self.root / "cache"
        cache.mkdir()
        path = cache / "sha2-0.10.9.crate"
        path.write_bytes(b"wrong cached original archive")
        before = path.read_bytes()
        with patch.object(preparation.urllib.request, "urlopen") as opened:
            with self.assertRaisesRegex(ValueError, "cached original archive bytes differ"):
                preparation.prepare(cache)
        opened.assert_not_called()
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(sorted(x.name for x in cache.iterdir()), [path.name])

    def test_symlink_entry_stops_before_network_and_preserves_target(self):
        cache = self.root / "cache"
        cache.mkdir()
        target = self.root / "target"
        target.write_bytes(b"unchanged target")
        path = cache / "sha2-0.10.9.crate"
        path.symlink_to(target)
        with patch.object(preparation.urllib.request, "urlopen") as opened:
            with self.assertRaisesRegex(ValueError, "regular, non-linked file"):
                preparation.prepare(cache)
        opened.assert_not_called()
        self.assertEqual(target.read_bytes(), b"unchanged target")
        self.assertTrue(path.is_symlink())

    def test_directory_symlink_is_rejected_before_cache_writes(self):
        actual = self.root / "actual"
        actual.mkdir()
        linked = self.root / "linked"
        linked.symlink_to(actual, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "must not contain symlinks"):
            preparation.ensure_directory(linked / "cache")
        self.assertEqual(list(actual.iterdir()), [])

    def test_existing_destination_is_never_overwritten_by_download(self):
        destination = self.root / "archive"
        destination.write_bytes(b"existing cache bytes")
        with patch.object(preparation.urllib.request, "urlopen",
                          return_value=Response(self.raw)):
            with self.assertRaises(FileExistsError):
                preparation.download_archive(self.package, destination)
        self.assertEqual(destination.read_bytes(), b"existing cache bytes")


if __name__ == "__main__":
    unittest.main()
