from itertools import permutations
import json
from pathlib import Path
import unittest

import numpy as np

from .counts import additions,assess,encode,independent,membership,predict,sum_rows,trial


class AllSubsets(unittest.TestCase):
    def test_permutations(self):
        for n in (1,3,5,7):
            m = membership(n)
            self.assertEqual(len(np.unique(m,axis=0)),1<<n)
            values = np.random.default_rng(n).random(1<<n)
            changes,phi = additions(values,m)
            ordered = []
            for p in permutations(range(n)):
                mask = 0
                contrib = np.zeros(n)
                for i in p:
                    nxt = mask|(1<<i)
                    contrib[i] = values[mask]-values[nxt]
                    mask = nxt
                ordered.append(contrib)
            np.testing.assert_allclose(np.mean(ordered,axis=0),phi,atol=1e-13)
            self.assertEqual(int(changes.sum()),n*(1<<(n-1)))

    def test_exact_ties(self):
        e,phi = additions(np.zeros(8),membership(3))
        np.testing.assert_array_equal(phi,0.)
        np.testing.assert_array_equal(e[:,1],[3,6,3])
        a = assess(np.array([[.5,.6,.5]]),np.array([1,1,0]),np.array([0,2]))
        np.testing.assert_allclose(a,[[[.205,.5],[.25,0]]])

    def test_client(self):
        y = np.array([1,1,0])
        z = np.array([0,1,2])
        records = [(z,np.arange(8,11),y)]
        m = sum_rows(records,12)
        c,r,_ = records[0]
        p = predict(m[None],c,r)[0]
        np.testing.assert_allclose(p,[.68,.68,.32])
        np.testing.assert_allclose(independent(records,records),p)
        self.assertNotEqual(p[0],predict(12*m[None],c,r)[0,0])

    def test_labels_cannot_change_the_fit(self):
        def fixture(t):
            return [([(0,None,j%2)],np.array([t])) for j in range(12)]
        a,m = encode([fixture(1)]*58)
        b,k = encode([fixture(1)]*57+[fixture(0)])
        x,y = [trial(p,n,1,np.arange(12)//4,full=False) for p,n in ((a,m),(b,k))]
        np.testing.assert_allclose(np.sqrt(x[:,:,0])+np.sqrt(y[:,:,0]),1.)
        np.testing.assert_array_equal(x[:,:,1]+y[:,:,1],1.)

    def test_record(self):
        r = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertFalse(r["passes"])
        cases = list(r["results"].values())
        self.assertEqual(sum(s["disjoint"]["worse"] for s in cases),48850)
        for case in cases:
            self.assertLess(case["disjoint_minus_matched"]["interval"][1],0.)
            for k in ("disjoint","matched"):
                d = case[k]
                self.assertEqual(sum(map(sum,d["edges"])),45056)
                self.assertAlmostEqual(d["shapley_same"]+d["shapley_other"],
                                       -d["full_minus_local"]["brier"])
