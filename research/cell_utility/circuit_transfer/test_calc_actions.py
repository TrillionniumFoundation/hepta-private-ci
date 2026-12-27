import json
from pathlib import Path
import unittest
import numpy as np
import calc_actions as c


class Action(unittest.TestCase):
    def test_pair(self):
        self.assertEqual(c.reward("2 things and 0",c.F(2)),[1,1,0,0])
        self.assertEqual(c.reward("2.50 then 0.5",c.F(5)),[0,0,0,1])
        self.assertEqual(c.actions("zero zeros"),[None]*4)
        np.testing.assert_array_equal(c.vector("40 apples","2 pears"),c.vector("5 apples","73 pears"))

    def test_partition(self):
        x = np.random.default_rng(4).normal(size=(80,7))
        y = (x[:,:4]>0).astype(float)
        states = [c.Moments(7) for _ in range(4)]
        for i,m in enumerate(states):
            m.add(x[i::4],y[i::4])
        for i in (None,0,1,2,3):
            valid = np.array([j for j in range(80) if j%4!=i])
            c.verify(c.merge(states,i),x,valid,y,np.arange(80))

    def test_bandit(self):
        partial = c.Selected(2)
        partial.add(np.eye(2),np.array([0,1]),np.array([1.,1.]))
        np.testing.assert_allclose(partial.solve(),[[0.5,0,0,0],[0,0.5,0,0]])
        with self.assertRaises(ValueError):
            partial.add(np.eye(2),np.array([0,1]),np.ones((2,4)))

    def test_current_not_read(self):
        rows = [("4 and 2","how many")]*16
        x = np.stack([c.vector(*v) for v in rows])
        ids = list(range(16))
        a = c.assess(ids,x,x,rows,lambda i:c.F(6))
        b = c.assess(ids,x,x,rows,lambda i:c.F(6 if i<12 else 2))
        self.assertEqual(a["seals"][:7],b["seals"][:7])
        self.assertNotEqual(a["results"]["base"]["hits"],b["results"]["base"]["hits"])


if __name__=="__main__":
    unittest.main()
