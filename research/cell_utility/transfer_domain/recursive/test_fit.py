import json
from pathlib import Path
import unittest

import numpy as np

from .fit import METHODS,controls,drop,quant,sequence,rebuild


class Updates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(240026)
        cls.anchor = rng.integers(0,2,(27,65)).astype(float)
        cls.p0 = rng.integers(-10000,10000,(65,2))
        cls.chunks = [(rng.integers(0,2,(n,65)).astype(float),
                       np.eye(2)[rng.integers(0,2,n)]) for n in [6,0,12,130,1]]

    def test_all_prefixes(self):
        args = self.anchor,self.p0,self.chunks
        heads,spans = controls(*args)
        for k in METHODS:
            w,_,_,_,_ = sequence(k,*args)
            np.testing.assert_array_equal(w,heads["soft"][1:])
        self.assertEqual(spans["rank"]+spans["free"],65)
        np.testing.assert_array_equal(heads["soft"][0],self.p0)

    def test_drop_reorder(self):
        args = self.anchor,self.p0,self.chunks
        _,_,_,inv,w = sequence("row",*args)
        for ids in [[1],[0,2],[2,0],[4,1,3,0,2]]:
            a,b = drop(inv,w,self.chunks,ids)
            c,d,_,_ = rebuild(*args,ids)
            np.testing.assert_allclose(a,c,atol=1e-10)
            np.testing.assert_array_equal(quant(b),quant(d))
        for ids in [[-1],[1,1],[5]]:
            with self.assertRaises(ValueError):
                drop(inv,w,self.chunks,ids)

    def test_replay(self):
        a = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual((len(a["rows"]),sum(a["rows"]),a["rows"].count(0)),(76,3831,22))
        self.assertEqual(set(k for k,v in a["checks"].items() if not v),{"airline","retail"})
        self.assertFalse(a["passed"])
        self.assertEqual(a["rank"]["rank"],45)
        self.assertEqual(max(a["rank"]["rounded_old_changes"]),7725)
        for k,v in a["benchmark"]["methods"].items():
            self.assertEqual(v["rounding"]+v["decision_disagreement"],0)
        for k,v in a["benchmark"]["removals"].items():
            self.assertFalse(v["rebuild_required"])
            self.assertEqual(v["rounding"],0)
        for entry in a["timings"]:
            self.assertEqual(set(entry["training"]),set(METHODS))
            self.assertTrue(all(len(v)==5 for v in entry["training"].values()))
