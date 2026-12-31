"""Offline root resolution for the additional Rust source manifest."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import unittest
from unittest.mock import patch
import verify_release as audit

class ReleaseRoots(unittest.TestCase):
    def test_predictor_root(self):
        root=audit.HERE.parents[2]
        key='predictor_revision_main.sha256'
        pin=audit.HERE/key
        self.assertEqual(audit.EXTERNAL[key],'predictor_main')
        self.assertEqual(audit.PINNED[key],audit.digest(pin))
        self.assertEqual(audit.verify_manifest(pin,root),9)
        with TemporaryDirectory() as folder:
            source=Path(folder)
            with self.assertRaises(FileNotFoundError):
                audit.verify_manifest(pin,source)
            for row in pin.read_text().splitlines():
                name=row.split()[1]
                path=source/name
                path.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(root/name,path)
            self.assertEqual(audit.verify_manifest(pin,source),9)
            path.write_bytes(path.read_bytes()+b'\n')
            with self.assertRaisesRegex(ValueError,'changed'):
                audit.verify_manifest(pin,source)

    def test_required_top(self):
        for key in ('nine.sha256','district_frozen.sha256','joint_typed.sha256'):
            self.assertIn(key,audit.PINNED)
            old=audit.digest
            with patch.object(audit,'digest',lambda p:'0'*64 if p.name==key else old(p)):
                with self.assertRaisesRegex(ValueError,'manifest changed'):
                    audit.verify({})

if __name__=='__main__':
    unittest.main()
