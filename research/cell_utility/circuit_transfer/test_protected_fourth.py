import tempfile
from pathlib import Path
import unittest
import numpy as np
import protected_fourth as f


class Holdout(unittest.TestCase):
    def setUp(self):
        self.info = dict(selection=[(i,1) for i in range(f.N)],
                         normalized="0000100000"+"0"*(f.N*10-10))
        self.acts = {k:np.zeros(10*f.N,dtype=int) for k in f.METHODS}
        self.acts["solve"][4] = self.acts["bp"][4] = 1

    def test_duplicate_changes_outcome(self):
        a = f.assess(self.acts,self.info,True,False)
        b = f.assess(self.acts,self.info,True,True)
        self.assertTrue(a["primary"])
        self.assertFalse(b["primary"])
        self.assertEqual(a["rows"]["solve"]["rescued"],1)
        self.assertEqual(sum(a["count"])-sum(b["count"]),1)

    def test_seal_exclusive(self):
        with tempfile.TemporaryDirectory() as td:
            dst = Path(td)/"choices"
            r = f.seal(self.acts,dst)
            with self.assertRaises(FileExistsError):
                f.seal(self.acts,dst)
            self.assertEqual(r,f.sha256(dst.read_bytes()).hexdigest())

    def test_quality_gates(self):
        self.assertFalse(f.assess(self.acts,self.info,False,False)["primary"])
        self.acts["L16"][0] = 1
        a = f.assess(self.acts,self.info,True,False)
        self.assertTrue(a["primary"])
        self.assertFalse(a["secondary"])
        self.acts["parent"][5] = 1
        self.acts["solve"][14] = 1
        a = f.assess(self.acts,self.info,True,False)
        self.assertFalse(a["primary"])
        self.assertEqual(a["rows"]["solve"]["broken"],1)
        self.assertGreater(sum(a["fresh_delta"]),0)
