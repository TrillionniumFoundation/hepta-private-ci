from dataclasses import replace
from fractions import Fraction as F
import unittest
import numpy as np

from compact import Batch
from memory import (VIEWS, attribute, forward, grad, init, paired, predict,
                    project, ridge, self_buffer)


def tiny():
    x = np.zeros((12,65),np.uint8)
    x[:,-1] = 1
    x[np.arange(12),np.arange(12)] = 1
    return Batch(x,np.arange(12)%3,np.repeat(np.arange(3),4),np.zeros(12,int),
                 np.zeros(12,int),np.tile(np.arange(4),3),3)


class Memory(unittest.TestCase):
    def test_order(self):
        data = tiny()
        x = project(data,"both")
        self.assertEqual(x.shape,(12,193))
        self.assertFalse(x[::4,64:-1].any())
        self.assertEqual(np.flatnonzero(x[3,64:-1]).tolist(),[2,66,81,96])
        self.assertEqual([project(data,k).shape[1] for k in VIEWS],[65,81,129,129,193])

    def test_future_label_and_reset(self):
        data = tiny()
        for j in range(12):
            change = data.y.copy()
            change[j] = (change[j]+1)%3
            rows = project(data,"both")!=project(replace(data,y=change),"both")
            self.assertEqual(np.flatnonzero(rows.any(1)).tolist(),list(range(j+1,(j//4+1)*4)))

    def test_contradiction(self):
        data = tiny()
        data.x[:,:64] = 0
        base,clock = [project(data,v) for v in ("base","clock")]
        self.assertEqual(attribute(base,base,data)[0],[4,1,3,2,1,4])
        self.assertEqual(attribute(clock,clock,data)[0],[4,4,4,4,0,4])

    def test_merge(self):
        data = tiny()
        w,d = ridge(data,project(data,"both"))
        self.assertEqual(d["recursive_ticks"],0)
        self.assertEqual(w.shape,(193,3))

    def test_vote(self):
        z = np.array([[1.,1.]])
        p = {"direct":np.zeros((2,3),dtype=np.int64)}
        for j in range(3):
            w = init(2,3,51+j)
            w[1].fill(0.)
            w[2][:,j] = 1.
            p["bp"+str(j+51)] = w
        self.assertEqual(predict(p,z)["vote"][0,0],0)
        p["bp51"] = p["bp53"]
        self.assertEqual(predict(p,z)["vote"][0,0],2)

    def test_feedback(self):
        data = tiny()
        x = project(data,"actions")
        p = {"bp"+str(s):init(129,3,s) for s in (51,52,53)}
        p["direct"] = np.zeros((129,3),np.int64)
        p["direct"][64,1] = 1
        before = self_buffer(p,x,data,"actions")
        x[:,64:-1] = 1
        after = self_buffer(p,x,data,"actions")
        self.assertEqual(after["direct"].tolist(),[0,1,0,1]*3)
        self.assertTrue(all(np.array_equal(before[k],after[k]) for k in before))

    def test_gradient(self):
        x = np.array([[1.,2.,1.],[-1.,1.,1.]])
        y = np.array([0,2])
        p = init(3,3,51)
        g = grad(x,y,p)
        def loss():
            v = forward(x,p)[0]
            return np.mean(np.log(np.exp(v).sum(1))-v[np.arange(2),y])
        for i,w in enumerate(p):
            for pos in [(0,0), (1,1),(-1,-1)]:
                old = w[pos]
                w[pos] = old+1e-6
                up = loss()
                w[pos] = old-1e-6
                lo = loss()
                w[pos] = old
                self.assertAlmostEqual((up-lo)/2e-6,g[i][pos],places=6)

    def test_pairs(self):
        self.assertEqual(paired([F(1),F(1),F(0)],[F(0)]*3),[2,0,1,"2/3","1/2"])
        self.assertEqual(paired([F(1)],[F(1)]),[0,0,1,"0","1"])


if __name__=="__main__":
    unittest.main()
