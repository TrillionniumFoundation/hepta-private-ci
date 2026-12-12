import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from short_tmp import OwnedTempRoot, inspect_root


class ShortRootControls(unittest.TestCase):
    def test_actual_child_inherits_same_canonical_private_root(self):
        old = {key: os.environ.get(key) for key in ("TMPDIR", "TMP", "TEMP")}
        with OwnedTempRoot() as owned:
            value = json.loads(subprocess.check_output([sys.executable, "-c",
                "import json,os,tempfile;print(json.dumps([os.environ[k] for k in ('TMPDIR','TMP','TEMP')]+[tempfile.gettempdir()]))"], text=True))
            self.assertEqual(value, [str(owned.path)] * 4)
            self.assertEqual(inspect_root(owned.path), owned.created)
            self.assertEqual(owned.created["mode"], "0o700")
            self.assertLessEqual(owned.created["path_bytes"], 32)
        self.assertTrue(owned.cleaned)
        self.assertFalse(owned.path.exists())
        self.assertEqual(old, {key: os.environ.get(key) for key in old})

    def test_symlink_root_and_parent_are_refused(self):
        with OwnedTempRoot() as owned:
            link = owned.path / "link"
            link.symlink_to(owned.path, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "canonical"):
                inspect_root(link)
            with self.assertRaisesRegex(ValueError, "canonical"):
                OwnedTempRoot(link)
            link.unlink()

    def test_existing_foreign_owned_root_is_refused(self):
        # GitHub and the local control user are unprivileged; this is an actual
        # foreign-owned directory, not a mocked ownership response.
        root = Path("/usr")
        self.assertNotEqual(root.stat().st_uid, os.geteuid())
        with self.assertRaisesRegex(ValueError, "not owned"):
            inspect_root(root)

    def test_mode_and_replaced_root_prevent_cleanup(self):
        owned = OwnedTempRoot()
        owned.path.chmod(0o755)
        with self.assertRaisesRegex(ValueError, "0700"):
            owned.cleanup()
        owned.path.chmod(0o700)
        original = owned.path.with_name(owned.path.name + "-held")
        owned.path.rename(original)
        owned.path.mkdir(mode=0o700)
        with self.assertRaisesRegex(ValueError, "changed"):
            owned.cleanup()
        owned.path.rmdir()
        original.rename(owned.path)
        owned.cleanup()

    def test_long_path_is_refused_before_child_execution(self):
        with OwnedTempRoot() as owned:
            parent = owned.path / ("p" * 33)
            parent.mkdir(mode=0o700)
            with self.assertRaisesRegex(ValueError, "32-byte"):
                OwnedTempRoot(parent)
            self.assertEqual(list(parent.iterdir()), [])


    def test_cleanup_removes_readonly_release_after_the_original_scope(self):
        owned = OwnedTempRoot()
        release = owned.path / "fleet" / "releases" / "initial-3"
        release.mkdir(parents=True)
        payload = release / "release.json"
        payload.write_bytes(b'{"frozen":true}\n')
        payload.chmod(0o400)
        directories = [release, release.parent, release.parent.parent]
        for path in directories:
            path.chmod(0o500)
        try:
            with owned:
                self.assertEqual(payload.read_bytes(), b'{"frozen":true}\n')
                self.assertEqual(payload.stat().st_mode & 0o777, 0o400)
                self.assertEqual([path.stat().st_mode & 0o777 for path in directories],
                                 [0o500, 0o500, 0o500])
            self.assertTrue(owned.cleaned)
            self.assertIsNone(owned.cleanup_error)
            self.assertFalse(owned.path.exists())
        finally:
            if owned.path.exists():
                for path in reversed(directories):
                    if path.exists():
                        path.chmod(0o700)
                owned.cleanup()

    def test_cleanup_preserves_external_symlink_and_hardlink_targets(self):
        external = OwnedTempRoot()
        target = external.path / "target"
        target.mkdir()
        payload = target / "release.json"
        payload.write_bytes(b"external-readonly-release")
        payload.chmod(0o400)
        target.chmod(0o500)
        before = (target.stat().st_ino, target.stat().st_mode,
                  payload.stat().st_ino, payload.stat().st_mode, payload.read_bytes())
        try:
            with OwnedTempRoot() as owned:
                (owned.path / "outside-directory").symlink_to(target, target_is_directory=True)
                (owned.path / "outside-file").symlink_to(payload)
                os.link(payload, owned.path / "external-hardlink")
            after = (target.stat().st_ino, target.stat().st_mode,
                     payload.stat().st_ino, payload.stat().st_mode, payload.read_bytes())
            self.assertEqual(after, before)
            self.assertTrue(owned.cleaned)
            self.assertFalse(owned.path.exists())
        finally:
            target.chmod(0o700)
            external.cleanup()

    def test_cleanup_preserves_unreadable_directory_error(self):
        owned = OwnedTempRoot()
        unreadable = owned.path / "unreadable"
        unreadable.mkdir()
        unreadable.chmod(0o000)
        try:
            with self.assertRaises(PermissionError):
                with owned:
                    pass
            self.assertFalse(owned.cleaned)
            self.assertIsNotNone(owned.cleanup_error)
            self.assertTrue(owned.path.exists())
        finally:
            unreadable.chmod(0o700)
            owned.cleanup()


if __name__ == "__main__":
    unittest.main()
