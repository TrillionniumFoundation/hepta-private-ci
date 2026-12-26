from hashlib import sha256
import json
import os
from pathlib import Path
import unittest

import numpy as np

import residual_check as v
from residual_check import D,Q,HERE


class Residual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads((HERE/"residual_check.json").read_bytes())

    def test_source(self):
        self.assertEqual(sha256((HERE/"residual.hia").read_bytes()).hexdigest(),
                         self.record["build"]["source"])
        self.assertEqual(self.record["synthetic"]["largest"],424572)
        self.assertEqual(sum(self.record["synthetic"]["checks"].values()),123)

    def test_accounting(self):
        t = self.record["total"]
        self.assertEqual(t["positions"],3072)
        self.assertEqual(t["unique"],2193)
        self.assertEqual((t["altered_kept"],t["altered_rejected"]),(1439,754))
        for key in t:
            self.assertEqual(sum(m.get(key,0) for p in self.record["actual"]
                                 for m in p["methods"].values()),t[key])
        for p in self.record["actual"]:
            for row in p["methods"].values():
                self.assertLessEqual(row["peak"],v.LIMIT)
                self.assertEqual(row["positions"],128)

    def test_threshold(self):
        a = np.eye(1,dtype=np.int64)*4
        h = np.array([[1]],np.int64)
        for offset in (-65537,-65536,0,65536,65537):
            q = h*(Q//4+offset)
            code,s = v.expect(a,h,q)
            self.assertEqual(code,0 if abs(offset)<=65536 else 2)
            self.assertEqual(s,16*offset**2 if not code else None)

    def test_host_encoding(self):
        h = np.zeros((D,78),np.int64)
        self.assertEqual(len(v.pack(np.eye(D,dtype=np.int64),h,h)),v.MAX)
        with self.assertRaises(ValueError):
            v.pack(np.eye(D,dtype=np.int64),h,h+8*Q+1)
        with self.assertRaises(ValueError):
            v.pack(np.eye(D,dtype=np.int64),h,h.astype(float))

    @unittest.skipUnless(all(os.getenv(k) for k in ("HIA","CC_HIA","TELE","MODES72")),"native replay")
    def test_all(self):
        self.assertEqual(v.verify(*(Path(os.environ[k]) for k in ("HIA","CC_HIA","TELE","MODES72"))),
                         self.record)


if __name__=="__main__":
    unittest.main()
