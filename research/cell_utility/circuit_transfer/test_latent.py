from fractions import Fraction as Q
import json
import os
from pathlib import Path
import unittest

import numpy as np

import latent_score as s
from latent_score import l,q,lf


class Math(unittest.TestCase):
    def setUp(self):
        z = np.random.default_rng(9847)
        self.x = z.normal(size=(14,9))
        self.y = np.eye(7)[z.integers(0,7,14)]
        self.u,self.v = z.normal(size=(9,4)),z.normal(size=(4,7))
        self.du,self.dv = z.normal(size=(9,4)),z.normal(size=(4,7))

    def test_gradient(self):
        n = len(self.x)
        for mode in ("linear","relu","cross_entropy"):
            relu = mode!="linear"
            if mode=="cross_entropy":
                a,b = q.gradient(self.x,self.y,self.u,self.v)
                def value(w):
                    return q.loss(self.x,self.y,w)
            else:
                args = (l.augmented if relu else l.moments)(self.x,self.y)
                first,second = l.derivatives(self.u,self.v,args,relu)
                a,b = first/n,second/n
                def value(w):
                    return l.error(self.x,self.y,w,relu)/(2*n)
            epsilon = 1e-6
            left = self.u-epsilon*self.du,self.v-epsilon*self.dv
            right = self.u+epsilon*self.du,self.v+epsilon*self.dv
            numeric = (value(right)-value(left))/(2*epsilon)
            self.assertAlmostEqual(float(numeric),float((a*self.du).sum()+(b*self.dv).sum()),places=6)

    def test_full_and_rank(self):
        a,b = l.moments(self.x,self.y)
        u,v,d = l.reduce(a,b,7)
        np.testing.assert_allclose(u@v,np.linalg.solve(a,b),atol=1e-12)
        for k in range(1,8):
            u,v,spec = l.reduce(a,b,k)
            self.assertEqual(u.shape,(9,k))
            self.assertAlmostEqual(l.error(self.x,self.y,(u,v)),len(self.x)-sum(spec[:k]**2),places=10)
            self.assertLessEqual(np.linalg.matrix_rank(u@v),k)
            self.assertTrue(np.allclose(d,spec))
        factor = l.exact(self.x,self.y,4)
        self.assertLessEqual(l.error(self.x,self.y,factor),l.error(self.x,self.y,(self.u,self.v)))

    def test_activation(self):
        g = np.random.default_rng(871)
        t = np.maximum(0.,g.normal(size=(20,6)))
        probabilities = q.softmax(t)
        np.testing.assert_allclose(probabilities.sum(1),np.ones(20),rtol=1e-12)
        np.testing.assert_allclose(q.softmax(t+132),probabilities,rtol=1e-12)
        self.assertEqual(q.active(self.x,(np.zeros_like(self.u),self.v)),[0,0])
        u,v = l.start(9,7,871)
        for mode in q.EXT:
            _,(a,b) = next(q.path(self.x,self.y,mode,871,.005,1))
            if mode!="cross_entropy":
                np.testing.assert_array_equal(a,u)
            self.assertGreater(float(np.linalg.norm(b)),0)


class Study(unittest.TestCase):
    def setUp(self):
        self.first,self.extras = s.locks()
        self.scores = json.loads((l.HERE/"latent_score.json").read_bytes())

    def test_controls(self):
        silent = 0
        for topic in s.TOPICS:
            a,b = self.first[topic],self.extras[topic]
            silent += sum(p[-1][-1][1][0]==0 for p in b["initial_relu"])
            self.assertEqual(b["selected"],"cross_entropy")
            for name in s.ALL:
                path = (a if name in s.ALL[:2] else b)["paths"][name]
                candidates = [(tuple(map(Q,row[2:4])),[item["seed"],item["lr"],row[0]])
                              for item in path["trials"] for row in item["runs"]]
                top = max(candidates,key=lambda pair:pair[0])
                self.assertEqual(top,(tuple(map(Q,path["dev"])),path["chosen"]))
            self.assertEqual(set(a["shards"]),{"15","14","13","11","7"})
            self.assertEqual(sum(v["rows"] for k,v in a["shards"].items() if k!="15"),3*a["n"])
            self.assertTrue(all(v["proof"]["gap"]>0 for v in a["shards"].values()))
        self.assertEqual(silent,10)

    def test_scores(self):
        rows = self.scores["panels"]
        self.assertEqual(len(rows),24)
        for k,val in s.summarize(rows).items():
            self.assertEqual(val,self.scores[k])
        self.assertEqual([sum(x[k] for x in rows.values()) for k in ("positions","episode","unknown")],
                         [49163,3648,9953])
        self.assertFalse(self.scores["passed"] or self.scores["supplement"] or self.scores["production"])
        for row in rows.values():
            self.assertEqual(row["score"]["jointFull"][1],row["score"]["pooledFull"][1])
        for g in self.scores["groups"]:
            for a,b in zip(g["score"]["joint16"],g["score"]["cross_entropy"]):
                self.assertLess(Q(a),Q(b))
        self.assertEqual(sum(p["score"]["joint16"][0][1] for p in rows.values()),10516)

    @unittest.skipUnless(os.getenv("SHOW80"),"public projections")
    def test_replay(self):
        self.assertEqual(s.run(Path(os.environ["SHOW80"])),self.scores)

    @unittest.skipUnless(os.getenv("SHOW80"),"public projections")
    def test_shards(self):
        t = l.st.read(Path(os.environ["SHOW80"])/"pub80a")
        for topic in s.TOPICS:
            self.assertEqual(lf.controls(t,topic),self.first[topic]["shards"])


if __name__=="__main__":
    unittest.main()
