#!/usr/bin/env python3
"""Verify natural symlink and observer-byte transport without native execution."""
import copy
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import patch_application_evidence as evidence
import qualification_custody as custody


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="application-evidence-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.work = self.root / "work"
        self.work.mkdir()
        (self.work / "observer").write_bytes(b"captured observer executable")
        (self.work / "observer").chmod(0o751)
        (self.work / "fixture").mkdir()
        self.outside = self.root / "outside"
        self.outside.mkdir()
        (self.outside / "marker").write_bytes(b"outside bytes must not be copied")
        (self.work / "fixture/link").symlink_to(self.outside, target_is_directory=True)
        self.archive, self.manifest = self.root / "work.tar.gz", self.root / "inventory.json"

    def test_archive_preserves_modes_and_links_without_copying_link_targets(self):
        result = evidence.freeze(self.work, self.archive, self.manifest, custody.identity)
        rows = json.loads(self.manifest.read_bytes())
        self.assertEqual(result["members"], 3)
        self.assertEqual(rows["observer"]["mode"], 0o751)
        self.assertEqual(rows["fixture/link"]["target"], str(self.outside))
        self.assertFalse(result["links_followed"])
        evidence.verify(self.archive, rows)
        with tarfile.open(self.archive) as bundle:
            self.assertEqual(bundle.getnames(), ["fixture", "fixture/link", "observer"])
            self.assertTrue(bundle.getmember("fixture/link").issym())
            self.assertEqual(bundle.extractfile("observer").read(), b"captured observer executable")

    def test_missing_duplicate_changed_and_escaping_members_are_rejected(self):
        evidence.freeze(self.work, self.archive, self.manifest, custody.identity)
        rows = json.loads(self.manifest.read_bytes())
        for mutation in ("missing", "duplicate", "changed", "escape"):
            with self.subTest(mutation=mutation), tarfile.open(self.archive) as original:
                members = original.getmembers()
                if mutation == "missing":
                    members = members[:-1]
                if mutation == "duplicate":
                    members.append(members[-1])
                changed = self.root / "changed.tar.gz"
                with tarfile.open(changed, "w:gz") as bundle:
                    for member in members:
                        info = copy.copy(member)
                        raw = original.extractfile(member).read() if member.isfile() else None
                        if mutation == "changed" and raw is not None:
                            raw = b"X" * len(raw)
                        if mutation == "escape":
                            info.name = "../escape"
                        bundle.addfile(info, None if raw is None else io.BytesIO(raw))
                with self.assertRaises(ValueError):
                    evidence.verify(changed, rows)

    def test_parent_swap_to_outside_link_cannot_capture_external_bytes(self):
        original = os.open
        swapped = False
        def swap(path, flags, *args, **kwargs):
            nonlocal swapped
            if path == "fixture" and not swapped:
                swapped = True
                (self.work / "fixture").rename(self.work / "original-fixture")
                (self.work / "fixture").symlink_to(self.outside, target_is_directory=True)
            return original(path, flags, *args, **kwargs)
        with patch.object(os, "open", swap), self.assertRaises(OSError):
            evidence.freeze(self.work, self.archive, self.manifest, custody.identity)
        self.assertTrue(swapped)
        self.assertFalse(self.archive.exists())
        self.assertFalse(self.manifest.exists())


if __name__ == "__main__":
    unittest.main()
