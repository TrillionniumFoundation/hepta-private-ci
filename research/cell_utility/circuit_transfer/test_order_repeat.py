import itertools
import unittest
import numpy as np
import order_repeat as r
import order_backprop as b


class Teacher(unittest.TestCase):
    def test_masked_gradient(self):
        rng = np.random.default_rng(403)
        x = b.inputs([((1,1,2),-1),((0,1),2),((1,2),0),((1,1),2)],3)
        y = np.array([1,0,2,1])
        p = b.init(rng,3)
        grad = b.gradient(x,y,p)
        def loss():
            _,scores = b.forward(x,p)
            return (np.logaddexp.reduce(scores,axis=1)-scores[np.arange(4),y]).mean()
        h = 1e-5
        for a,g in zip(p,grad,strict=True):
            for i in np.ndindex(*a.shape):
                old = a[i]
                a[i] = old+h
                plus = loss()
                a[i] = old-h
                minus = loss()
                a[i] = old
                self.assertAlmostEqual(g[i],(plus-minus)/(2*h),places=7)

    def test_subtraction(self):
        banks = [[(1,2,0),(2,2,1),(2,2,1)],[(1,0),(0,3),(0,1,1,1)],[(2,2,1)],[(3,3)]]
        parts = r.subsets(banks,3,banks[0])
        self.assertEqual(len(parts),7)
        self.assertEqual(parts["0"][1],3)
        self.assertEqual(r.generate((0,1,2),r.fit(banks[0]),"conditional"),(1,2,0))
        self.assertEqual(r.memory(banks[0])[(1,2,2)],(2,2,1))

    def test_rollout(self):
        bank = [(0,0,0),(1,1,1),(0,0,1),(2,1)]
        test = list(itertools.product(range(3),repeat=4))
        metrics,_ = r.evaluate([bank,bank,bank],test)
        for out in metrics.values():
            self.assertEqual(out["all"][0],81)
            self.assertEqual(out["all"][1],15)
            self.assertEqual(out["new"],out["all"])
        res,_ = b.train(bank,test,3,11701)
        self.assertTrue(all(e["all"][1]==15 for e in res.values()))


if __name__=="__main__":
    unittest.main()
