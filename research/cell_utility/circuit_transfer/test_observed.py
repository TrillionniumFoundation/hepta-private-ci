import json
import os
from pathlib import Path
import unittest
import numpy as np
import observed as o
import observed_replay as e


class Partial(unittest.TestCase):
    def test_unbiased(self):
        rnd = np.random.default_rng(6183)
        for _ in range(65):
            p = o.project(rnd.normal(size=(4,9)))
            gain = rnd.random((4,4,4))-.5
            targets = np.stack([gain[:,np.arange(4),v].mean(-1) for v in o.G],axis=1)
            for whole in (False,True):
                total = np.zeros_like(targets)
                for j in o.base.J:
                    observed = gain[:,np.arange(4),o.G[j]]
                    estimate = o.estimate(p,np.full(4,j),observed,whole)
                    total += p[:,j,None]*estimate
                np.testing.assert_allclose(total,targets,atol=1e-13,rtol=0)

    def test_hidden_responses(self):
        c = np.ones((4,4),np.int64)
        reward = np.zeros((4,9,4),np.int64)
        indices = np.array([[0,3],[1,4],[2,5],[2,7]])
        a = e.send((c,reward),indices)
        reward[:,8] = 1
        self.assertEqual(e.send((c,reward),indices),a)
        self.assertNotEqual(e.send((c,reward),np.full((4,2),8)),a)
        self.assertEqual(len(a),64)

    def test_step(self):
        agent = o.Selected("history",1)
        x = np.full((4,1),.5)
        wire = o.observed(np.ones((4,1,4),int),np.ones((4,4),int))
        self.assertRaises(ValueError,agent.learn,0,wire)
        self.assertRaises(ValueError,agent.choose,x*2)
        prediction = agent.choose(x)
        self.assertTrue((prediction==4).all())
        self.assertRaises(ValueError,agent.choose,x)
        self.assertRaises(ValueError,agent.learn,1,wire)
        self.assertRaises(ValueError,agent.learn,0,wire[:-1])
        prediction[:] = -1
        self.assertEqual(agent.learn(0,wire)[0],1)
        self.assertEqual(agent.full[0],4)
        self.assertEqual(agent.round,1)

    def test_scope(self):
        self.assertRaises(ValueError,o.observed,np.ones((4,2,4),int),np.full((4,4),64))
        self.assertRaises(ValueError,o.decode,bytes(32),1)
        self.assertRaises(ValueError,o.decode,bytes([2,1])*16,1)
        self.assertRaises(ValueError,o.observed,np.ones((4,2,4),int),np.zeros((4,4),int))
        self.assertRaises(ValueError,o.observed,np.ones((4,2,4),int)*4,np.ones((4,4),int))

    def test_receipt(self):
        d = json.loads((e.HERE/"observed.json").read_bytes())
        self.assertFalse(d["passed"] or d["production"])
        self.assertEqual((d["n"],d["steps"],d["bytes"],d["extra"],d["longest"]),
                         (1024,49163,29184,0,47))
        self.assertEqual(d["scenario"],[True]*4+[False,True])
        t = d["totals"]
        for k in o.NAMES:
            self.assertAlmostEqual(np.mean([r[k]["mean"] for r in d["panels"].values()]),t[k]["mean"])
            self.assertEqual(sum(r[k]["perfect"] for r in d["panels"].values()),0)
        self.assertLess(d["halfway"]["mean"],0)
        fraction = (t["history"]["mean"]-t["start"]["mean"])/(t["feedback"]["mean"]-t["start"]["mean"])
        self.assertAlmostEqual(fraction,0.30179295,6)

    @unittest.skipUnless(os.getenv("SWAP"),"requires public hit masks")
    def test_replay(self):
        self.assertEqual(e.run(Path(os.environ["SWAP"])),
                         json.loads((e.HERE/"observed.json").read_bytes()))


if __name__=="__main__":
    unittest.main()
