import os
import json
import unittest
from pathlib import Path

import numpy as np

import packed_update as p


class Storage(unittest.TestCase):
    def setUp(self):
        self.saved = json.loads(Path(__file__).with_name("packed_time.json").read_bytes())

    def test_empty_and_growing(self):
        for n in [0,1,4]:
            a = np.eye(n)/4
            b = p.resize(a,7,regularize=True)
            np.testing.assert_array_equal(b,np.eye(7)/4)
        a = np.array([[1,2],[3,4]],np.int64)
        b = p.resize(a,3,[1,-1,0])
        np.testing.assert_array_equal(b,[[2,0,1],[4,0,3],[0,0,0]])
        c = p.resize(np.zeros((0,0),np.int64),2,[-1,-1])
        np.testing.assert_array_equal(c,np.zeros((2,2)))
        d = p.resize(a,2,[0,1,-1])
        np.testing.assert_array_equal(d,[[1,2,0],[3,4,0]])

    def test_inverse_map_and_scatter(self):
        a = p.Packed("packed_recursive")
        a.indices = np.array([5,2,11])
        x = np.array([[1,1,0],[1,0,0],[1,0,1]])
        a.g = x.T@x
        a.h = np.zeros((3,len(a.labels)),np.int64)
        a.h[:,:3] = x.T
        old,rhs = a.canonical()
        take = np.arange(p.D)
        take[[2,5,7]] = [7,2,5]
        a.indices = np.argsort(take)[a.indices]
        new,rhs2 = a.canonical()
        np.testing.assert_array_equal(new,old[np.ix_(take,take)])
        np.testing.assert_array_equal(rhs2,rhs[take])
        np.testing.assert_array_equal(a.indices,[7,5,11])

    def test_counts(self):
        self.assertEqual(len(self.saved["streams"]),6)
        for row in self.saved["streams"]:
            self.assertTrue(row["aligned"])
            for value in row["methods"].values():
                item = value["result"]
                self.assertEqual(item["predictions_changed"]+item["fallback"]+item["different"],0)
                self.assertEqual(item["episodes"],128)
                self.assertEqual(sorted(v["rank"] for v in value["clock"]),list(range(4)))
        for k in p.METHODS:
            vals = [row["methods"][k]["result"] for row in self.saved["streams"]]
            for name,total in (("moves",31),("coefficients",7179295),("positions",11352),
                               ("grows",50 if k.startswith("packed") else 0)):
                self.assertEqual(sum(v[name] for v in vals),total)
        self.assertFalse(self.saved["production"])

    def test_primary_pairs(self):
        diffs = [[(x["cpu"]-y["cpu"])/1e6 for x,y in
                  zip(t["methods"]["packed_recursive"]["clock"],
                      t["methods"]["active_direct"]["clock"],strict=True)]
                 for t in self.saved["streams"]]
        self.assertEqual(np.sum(np.array(diffs)<0),24)
        self.assertAlmostEqual(np.median(np.sum(diffs,axis=0)),-80.45831,places=5)

    @unittest.skipUnless(os.getenv("TELE") and os.getenv("MODES72"),"requires public archives")
    def test_recompute(self):
        v = p.run(Path(os.environ["TELE"]),Path(os.environ["MODES72"]))
        for a,b in zip(v["streams"],self.saved["streams"],strict=True):
            self.assertEqual((a["topic"],a["target"],a["aligned"]),(b["topic"],b["target"],True))
            for k in p.METHODS:
                self.assertEqual(a["methods"][k]["result"],b["methods"][k]["result"])


if __name__=="__main__":
    unittest.main()
