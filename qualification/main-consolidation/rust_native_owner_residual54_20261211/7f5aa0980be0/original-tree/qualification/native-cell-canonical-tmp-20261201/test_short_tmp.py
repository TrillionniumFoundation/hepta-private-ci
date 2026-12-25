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


if __name__ == "__main__":
    unittest.main()
