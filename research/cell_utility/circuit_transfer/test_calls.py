from fractions import Fraction as F
from itertools import permutations,product
import os
import json
import unittest
import numpy as np
import calls_score as r
from calls_fit import order


class Calls(unittest.TestCase):
    def test_null(self):
        y = np.array([[0,1,0],[0,1,1],[0,0,0],[0,0,1]])
        c = 1+np.arange(y.size).reshape(y.shape)
        for phi in product((-1,1,2),repeat=4):
            actual = r.null(y,c,phi)
            entries = [r.measure(y,c,np.array(t),0) for t in permutations(phi)]
            self.assertEqual([F(sum(v),24) for v in zip(*entries)],actual)

    def test_upper(self):
        y = np.array([[0,1,0],[0,1,1],[0,0,0],[0,0,1]])
        c = 1+np.arange(y.size).reshape(y.shape)
        for bins in ((0,0,0,0),(0,1,1,0),(9,4,6,31)):
            classes = sorted(set(bins))
            choices = product((-1,1,2),repeat=len(classes))
            best = max(r.measure(y,c,np.array([v[classes.index(k)] for k in bins]),0)[0]
                       for v in choices)
            self.assertEqual(r.upper(y,c,np.array(bins),0)[0],best)

    def test_order(self):
        self.assertEqual(order([20,10,10],[1,9,2],0),2)
        self.assertEqual(order([20,0,-4],[1,9,2],0),-1)

    def test_raw(self):
        for k,row in json.loads((r.HERE/"calls_summary.json").read_bytes()).items():
            recorded = json.loads((r.HERE/("verified_"+k+".json")).read_bytes())["total"]
            for name,tag in [("popular","global_top"),("recovery","learned")]:
                _,tries,saved,use = row["scores"][name]
                self.assertEqual([tries,saved,use],[recorded["retry"],recorded["rescued_"+tag],
                                                   recorded["extra_"+tag]])
            for profit,tries,saved,use in row["scores"].values():
                self.assertEqual(F(profit),200*F(saved)-F(use))
            self.assertEqual(row["scores"]["shrink"][1],row["scores"]["null"][1])
            self.assertEqual(row["cap"],sorted(row["cap"]))

    @unittest.skipUnless(os.getenv("MATRIX"),"fixed inputs")
    def test_replay(self):
        _,p = r.validate(os.environ["MATRIX"])
        v = r.evaluate(p,json.loads((r.HERE/"calls_lock.json").read_bytes()))
        for k,x in v.items():
            self.assertEqual(json.loads(json.dumps(x,default=str)),
                             json.loads((r.HERE/("calls_"+k+".json")).read_bytes()))
