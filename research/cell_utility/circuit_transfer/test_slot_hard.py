from collections import Counter
from fractions import Fraction as F
from itertools import permutations
from pathlib import Path
from statistics import median
import json
import unittest
import numpy as np

import slot_hard as h


def data(name):
    return json.loads(Path(__file__).with_name("slot_"+name+".json").read_bytes())


class Material(unittest.TestCase):
    def test_padding(self):
        a = np.array([[-np.inf,1.,.25],[0.,-np.inf,-.0001],[-4.,-.5,-np.inf]])
        b = h.padded(a,1)
        self.assertEqual(b[0,1],1+2.**-12)
        self.assertEqual(b[1,0],0)
        self.assertEqual(b[1,2],-.00005)
        self.assertEqual(b[2,1],-.5+2.**-12)
        self.assertFalse(np.isnan(b).any())

    def test_bound(self):
        # Minimize w^2 under w >= 1/2. The exact optimal multiplier is 1.
        for d in (.25,.5,.75):
            y = np.array([[0.,1.],[0.,0.]])
            p = h.cert.certificate(np.ones((2,1)),np.array([[0.],[1.]]),np.array([[1.],[0.]]),
                        np.zeros(2,int),np.array([[d]]),y,1,1,.5)
            bounds = h.hard(p,y)
            if d<.5:
                self.assertIsNone(bounds)
            else:
                self.assertEqual(F(bounds["upper"]),F(d)**2)
                self.assertLessEqual(F(bounds["lower"]),F(1,4))
                self.assertEqual(F(bounds["gap"])==0,d==.5)

    def test_full(self):
        saved = data("score")
        for tag,group in data("hard").items():
            self.assertEqual(len(group),8)
            for i,row in enumerate(group):
                a,b = row["plain"],row["padded"]
                self.assertEqual(a["matrix"],data("fast")[tag][i]["matrix"])
                self.assertGreater(a["bad"],0)
                self.assertIsNone(a["bound"])
                self.assertEqual(b["bad"],0)
                self.assertEqual(b["checks"],417*511)
                self.assertEqual(b["status"],"complete")
                self.assertEqual(b["training"],72)
                self.assertEqual(b["old"]["changed"],0)
                q = b["bound"]
                self.assertEqual(F(q["upper"])-F(q["lower"]),F(q["gap"]))
                self.assertEqual(F(q["relative"]),F(q["gap"])/F(q["upper"]))
                self.assertTrue(0<=F(q["relative"])<F(127,100000))
                if i==4:
                    self.assertEqual(row["changes"],[0,0])
                    for r in (a,b):
                        panel = r["fresh"]
                        self.assertEqual(panel["matrix"],saved["models"][tag]["cone"]["fresh"]["matrix"])
                        self.assertEqual(panel["accepted"],0)
                        for key in ("actions","top"):
                            self.assertEqual(panel["native"][key],0)

    def test_clock(self):
        for table in data("speed").values():
            rows = table["rows"]
            self.assertEqual(Counter(tuple(x["order"]) for x in rows),
                             Counter(list(permutations(("bp","plain","padded")))*2))
            for name,d in table["summary"].items():
                for i,k in enumerate(("cpu","wall")):
                    self.assertEqual(d[k],[median(r[name][i] for r in rows),
                               median(r[name][i]+r["common"][i] for r in rows),
                               sum(r[name][i]<r["bp"][i] for r in rows)])
