from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import struct
import unittest

from .account import report
from .run import prices


class Archive(unittest.TestCase):
    def test_all_members(self):
        out = json.loads(Path(__file__).with_name("results.json").read_bytes())
        z = [(v["left"],v["right"],v["index"]) for v in out["segments"]]
        self.assertEqual(z,[(0,443,10),(444,4505,479),(4506,8192,489)])
        self.assertGreater(min(F(v["minimum"]) for v in out["segments"]),F(1,2000000))
        self.assertEqual(out["archive"]["479"]["word"],out["word"])
        for s,v in out["sizes"].items():
            ans = [i for q in prices(int(s)) for a,b,i in z if a<=q<=b]
            self.assertEqual(len(ans),int(s))
            self.assertEqual(v["models"],sorted(set(ans)))
            self.assertEqual(sha256(b"".join(struct.pack("<q",i) for i in ans)).hexdigest(),v["sha256"])

    def test_timings(self):
        self.assertEqual(report(),json.loads(Path(__file__).with_name("comparison.json").read_bytes()))
        self.assertTrue(report()["hot"])
        self.assertFalse(report()["one_percent_inclusive"])
