import json
import os
from pathlib import Path
import unittest

import numpy as np

from talk_data import HERE, INFO
from talk_design import D, N, block, limits, misplaced
from talk_fit import metrics, ridge, study


def demo():
    x = np.zeros((6,D),dtype=np.int8)
    x[:,-1] = 1
    x[1:3,40] = 1
    return dict(x=x, y=np.column_stack(([1,1,2,2,3,3],[0]*6)).astype(np.int8),
                offset=np.array([0,3,6]),keys=["a","b"])


class Talk(unittest.TestCase):
    def test_future_hidden(self):
        d = demo()
        take = np.ones(2,dtype=bool)
        a = block(1,d,take,2)
        d["y"][1:3,0] = [4,5]
        d["x"][2,60] = 1
        b = block(1,d,take,2)
        np.testing.assert_array_equal(a.z,b.z)
        self.assertFalse(np.array_equal(a.count,b.count))
        self.assertEqual(b.z[1,:11].sum(),.5)
        self.assertEqual(b.z[1,2],.5)
        self.assertEqual(b.z[0,1],.5)

    def test_repeats(self):
        d = demo()
        a = block(1,d,np.ones(2,dtype=bool),1)
        self.assertEqual(a.count[0,0],2)
        self.assertEqual(a.y[0,0],1)
        self.assertEqual(limits(a)["oracle"],1)
        self.assertEqual(limits(a)["mixed"],1)
        raw, first = misplaced(d)
        np.testing.assert_array_equal(raw[-1],a.count.sum(axis=0))
        np.testing.assert_array_equal(first[-1],a.y.sum(axis=0))
        self.assertFalse(np.array_equal(first,a.z.T@a.y))
        d["x"][1:3,40] = 0
        self.assertEqual(len(block(1,d,np.ones(2,dtype=bool),4).z),0)

    def test_same_query_reduction(self):
        a = block(1,demo(),np.ones(2,dtype=bool),1)
        b = ridge(a.z,a.y)
        c = ridge(a.z,a.z.T@a.y,moments=True)
        np.testing.assert_allclose(b,c)
        np.testing.assert_allclose(a.z@b,np.broadcast_to(a.y.mean(axis=0),a.y.shape))

    def test_budgets(self):
        scores = np.zeros((2,N))
        truth = scores.astype(bool)
        truth[0,[0,3]] = True
        result = metrics(truth,truth,scores)
        self.assertEqual(result["covered"]["2"],[1,0,1])
        self.assertEqual(result["covered"]["4"],[2,1,2])

    def test_receipt(self):
        self.assertEqual(sum(t["size"] for t in INFO["files"]),313402141)
        data = json.loads((HERE/"talk_set.json").read_bytes())
        self.assertEqual([r["scores"]["set"]["all"]["exact"] for r in data.values()],
                         [762,1714,2228])
        for d in data.values():
            for method in d["scores"].values():
                for panel,row in method.items():
                    key = "test" if panel=="all" else "common"
                    meta = d[key]
                    self.assertLessEqual(row["exact"],meta["oracle"])
                    self.assertEqual(row["selected"],meta["distinct_targets"]+row["extra"]-row["missed"])
                    full = [row["covered"][str(j)][0] for j in (2,4,6)]
                    self.assertEqual(full,sorted(full))
                    for v in row["covered"].values():
                        self.assertEqual(v[0]-v[1],meta["empty"])

    @unittest.skipUnless(os.getenv("TALK_CACHE"),"full public projections")
    def test_replay(self):
        actual,_ = study(Path(os.environ["TALK_CACHE"]))
        self.assertEqual(actual,json.loads((HERE/"talk_set.json").read_bytes()))
