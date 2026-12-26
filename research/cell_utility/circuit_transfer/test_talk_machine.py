import json
from pathlib import Path
import unittest


class IndependentReplay(unittest.TestCase):
    def test_sources(self):
        root = Path(__file__).resolve().parent
        def read(name):
            return json.loads((root/(name+".json")).read_bytes())
        x86 = read("talk_machine_x86")
        arm = read("talk_machine_arm")
        spec = read("talk_manifest")
        self.assertEqual(x86["files"],arm["files"])
        self.assertEqual(x86["files"],len(spec["files"]))
        self.assertEqual(x86["public"],arm["public"])
        self.assertEqual(x86["public"],spec["commit"])
        self.assertEqual(x86["design"],arm["design"])
        self.assertEqual(x86["report"],read("talk_wire"))
        self.assertEqual(arm["report"]["zlib"],"1.2.12")
        self.assertEqual(x86["report"]["zlib"],"1.3.1")
        self.assertEqual(dict(arm["report"],zlib=None),dict(x86["report"],zlib=None))
        self.assertFalse(x86["warnings"])
        self.assertEqual(sum(arm["warnings"].values()),5589)
