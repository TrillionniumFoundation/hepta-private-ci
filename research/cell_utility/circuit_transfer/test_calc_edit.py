from pathlib import Path
import json
import unittest
import numpy as np
import calc_edit as e


class Numerics(unittest.TestCase):
    def test_gradient(self):
        rng = np.random.default_rng(8)
        x = rng.normal(size=(13,5))
        y = rng.normal(size=13)
        for method in ("linear","residual"):
            model = e.Learner(method,5)
            for w in model.params:
                w[:] = rng.normal(size=w.shape)*0.2
            for w,g in zip(model.params,model.grad(x,y),strict=True):
                for idx in np.ndindex(w.shape):
                    v = w[idx]
                    w[idx] = v+1e-5
                    plus = model.loss(x,y)
                    w[idx] = v-1e-5
                    minus = model.loss(x,y)
                    w[idx] = v
                    self.assertAlmostEqual((plus-minus)/2e-5,g[idx],places=7)

    def test_ridge(self):
        rng = np.random.default_rng(36)
        batches = []
        m = e.Learner("write",5)
        for _ in range(7):
            x = rng.normal(size=(19,5))
            x[:,3] = x[:,0]
            y = rng.normal(size=19)
            m.update(x,y)
            batches.append((x,y))
            self.assertLess(e.verify(batches,m),1e-11)

    def test_change(self):
        u = e.Learner("single",3)
        u.update(np.array([[1.,2.,0.]]),np.array([1.]))
        np.testing.assert_allclose(u.params[0],[1/6,2/6,0])

    def test_feed(self):
        f = e.p.features("2 bags 4")
        a = e.s.unit(0,0,f,(("+",("x",0),("x",1)),))
        b = e.s.unit(1,1,f,(("-",("x",0),("x",1)),))
        v = ([0],[f],[(0,3)],[a,b,b],[1],["6"])
        idx,y,out = e.execute(*v,False)
        self.assertEqual((idx,list(y),out),([1],[0],[[1,0,1,0,0]]))
        idx,y,out = e.execute(*v,True)
        self.assertEqual((idx,list(y),out),([0,1,2],[1,0,0],[[1,0,1,1,1]]))

    def test_empty(self):
        x = np.ones((3,32))
        for method in e.METHODS:
            learner = e.Learner(method)
            self.assertEqual(e.choose(learner,x,[(0,0),(0,2),(2,3)]),[-1,0,2])


    def test_receipt(self):
        r = json.loads((e.p.HERE/"calc_edit.json").read_bytes())
        self.assertEqual(e.summarize(r,r["timing_ns"]),r["summary"])
        self.assertEqual([v["order"][0] for v in r["timing_ns"]],list(e.METHODS))
        self.assertEqual(len(set(r["sealed"])),8)
        self.assertEqual(sum(v[0] for v in r["panels"]),e.s.N)
        self.assertEqual(sum(v[2] for v in r["panels"]),1315)
        self.assertLess(r["max_weight_gap"],1e-9)
        self.assertEqual(r["passed"],all(v["passed"] for v in r["summary"].values()))
        for regime in e.FEEDBACK:
            base = r["scores"][regime]["nearest"]
            self.assertEqual((base["correct"],base["calls"]),(67,5122))
            for d in r["scores"][regime].values():
                self.assertLessEqual(d["correct"],r["oracle"])
                self.assertEqual(d["new"]-d["lost"],sum(d["owners"]))
                self.assertEqual(d["correct"],67+sum(d["owners"]))
                self.assertTrue(d["changed"]>=d["new"]+d["lost"])
                if regime=="selected":
                    self.assertEqual(d["other_calls"],0)
                else:
                    self.assertEqual(d["calls"]+d["other_calls"],base["calls"]+base["other_calls"])
        self.assertFalse(r["production"])


if __name__=="__main__":
    unittest.main()
