from fractions import Fraction as Q
from itertools import product
import json
import os
from pathlib import Path
from types import SimpleNamespace
import unittest

import numpy as np
import rename_tools as r


class Counterfactual(unittest.TestCase):
    def test_pair(self):
        items = list(product(range(2),range(2),range(1,4),range(1,4),range(1,4)))
        g,h,s,t,u = np.asarray(items).T
        p = r.combine(g*s,h*t,s,t,u)
        self.assertEqual(set(p),set(r.MODES))
        self.assertTrue(np.array_equal(g*t,p["rank"]))
        self.assertTrue(np.array_equal(h*s,p["gate"]))
        self.assertTrue(np.array_equal(g*u,p["conditional"]))
        self.assertTrue(np.array_equal(g*(h*t+(1-h)*s),p["agree"]))

    def test_refuse_mismatch(self):
        x = np.array([1,0])
        y = np.array([2,2])
        with self.assertRaises(ValueError):
            r.combine(x,x,y,y,y)

    def test_precharged_example(self):
        self.assertEqual(r.error_range((0,0,1)),(Q(3,4),0,1))
        for counts in product(range(4),repeat=3):
            if sum(counts):
                p,lo,hi = r.error_range(counts)
                self.assertTrue(0<=lo<=p<=hi<=1)
                self.assertEqual(r.error_range(counts[::-1]),(1-p,1-hi,1-lo))

    def test_ceiling(self):
        rows = [SimpleNamespace(x=k,y=v) for k,v in ((0,1),(0,1),(0,3),(0,0),(2,1),(3,0),(3,1))]
        self.assertEqual(r.upper(rows,(1,1,1,1,1,0,0)),
                         dict(fixed_reply=1,free_names=4,equal_features=3,conflicting=1))


class Data(unittest.TestCase):
    def setUp(self):
        self.record = json.loads(Path(__file__).with_name("rename.json").read_bytes())

    def test_conservation(self):
        for fold in self.record["folds"]:
            for pair in fold["pairs"].values():
                q = pair["quality"]
                for mode,line in q.items():
                    self.assertEqual(line["hits"],q["before"]["hits"]+line["corrected"]-line["lost"])
                    self.assertEqual(line["switched"],line["flipped"]+line["renamed"])
                    if mode in r.HARD:
                        self.assertEqual(line["flipped"],0)
                        self.assertEqual(line["false_tool"],q["before"]["false_tool"])
                        self.assertEqual(line["missed"],q["before"]["missed"])

    def test_primary(self):
        k = self.record["summary"]["three-roles"]
        target = k["private"]["rank"]
        for field in r.BALANCED:
            self.assertGreater(Q(target[field+"_min"]),Q(k["all"]["before"][field]))
        self.assertTrue(target["pass"])
        self.assertEqual(k["cost"]["interaction"],-26)
        self.assertEqual(k["all"]["rank"]["hits"]-k["all"]["before"]["hits"],32)
        self.assertEqual(self.record["summary"]["own-all"]["private"]["conditional"]["balanced_wins"],8)

    @unittest.skipUnless(os.getenv("TAU"),"requires public archives")
    def test_replay(self):
        self.assertEqual(self.record,r.run(Path(os.environ["TAU"])))


if __name__=="__main__":
    unittest.main()
