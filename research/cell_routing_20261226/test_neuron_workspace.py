import tempfile
from pathlib import Path
import unittest

from neuron_workspace import CRATES,HERE,UPSTREAM,verify
import json


class Workspace(unittest.TestCase):
    def test_manifest_shape(self):
        doc = json.loads((HERE/"neuron_files.json").read_bytes())
        self.assertEqual(doc["sha"],UPSTREAM)
        files = doc["files"]
        self.assertEqual(files,sorted(files))
        self.assertEqual(len({k for k,n,h in files}),229)
        self.assertEqual(sum(n for k,n,h in files),5409918)
        for p,n,h in files:
            self.assertFalse(Path(p).is_absolute())
            self.assertNotIn("..",Path(p).parts)
            self.assertRegex(h,r"^[0-9a-f]{40}$")
        for crate in CRATES:
            self.assertIn("codex-rs/"+crate+"/Cargo.toml",[p for p,_,_ in files])

    def test_projected_lock(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            rs = root/"codex-rs"
            rs.mkdir()
            (root/"original").mkdir()
            a = ''.join('[[package]]\nname="codex-'+c+'"\nversion="0.0.0"\n' for c in CRATES)
            a += '[[package]]\nname="example"\nversion="1"\nsource="registry+sample"\nchecksum="'+'a'*64+'"\n'
            (root/"original"/"Cargo.lock").write_text(a+'[[package]]\nname="other"\nversion="2"\n')
            tmp = rs/"Cargo.lock"
            tmp.write_text(a)
            self.assertEqual(verify(rs)[0],4)
            for old,new in [('a'*64,'b'*64),('registry+sample','registry+different'),
                            ('version="1"','version="2"'),('codex-hepta-types','changed')]:
                tmp.write_text(a.replace(old,new))
                with self.assertRaises(ValueError):
                    verify(rs)

    def test_nonfatal_command_reporting_still_blocks_qualification(self):
        from neuron_workspace import qualified
        commands = {k:{"status":0} for k in ("rust","metadata","compile","lint","format","nextest")}
        doc = {"commands":commands}
        self.assertFalse(qualified(doc))
        commands["nextest"]["groups"] = {"codex-hepta-types/passed":90,"codex-hepta-neuron/passed":322,
                                         "codex-hepta-infer-core/passed":115}
        self.assertTrue(qualified(doc))
        for k in commands:
            commands[k]["status"] = 100
            self.assertFalse(qualified(doc))
            commands[k]["status"] = 0
        commands["nextest"]["status"] = "unavailable"
        self.assertFalse(qualified(doc))
