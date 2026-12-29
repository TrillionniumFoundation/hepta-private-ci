from itertools import product
import unittest
import numpy as np

from heads_panel import encode
from heads_route import counts,posterior,route
from prefix_kernel import online


class Heads(unittest.TestCase):
    def test_sequential(self):
        rng = np.random.default_rng(54)
        lens = np.array([1,19,9,19,3,200,900])
        for d in (5,6,7,9):
            p = np.exp(-15*rng.random((int(sum(lens)),d)))
            cost,y,regret = posterior(p,lens)
            old,_ = online(p,lens)
            np.testing.assert_allclose(y,old[:,1],rtol=1.e-13,atol=0)
            self.assertAlmostEqual(cost.sum(),-np.log(y).sum(),8)
            self.assertLess(regret[1],np.log(d)+1.e-9)

    def test_no_metadata(self):
        rng = np.random.default_rng(21)
        for k in (1,5,29):
            p = rng.uniform(.01,.99,(k+11,5))
            _,a,_ = posterior(p,np.array([k+11]))
            _,b,_ = posterior(p,np.array([k,11]))
            np.testing.assert_array_equal(a[:k],b[:k])
            _,c,_ = posterior(p[k:],np.array([11]))
            np.testing.assert_array_equal(c,b[k:])

    def test_predictable(self):
        p = np.random.default_rng(63).dirichlet(np.ones(4),size=(8,5))
        for i in (0,1,4,7):
            values = []
            for j in range(4):
                q = p[:,:,0].copy()
                q[i] = p[i,:,j]
                _,y,_ = posterior(q,np.array([8]))
                values.append(y[i])
            self.assertAlmostEqual(sum(values),1.,13)
        for prefix in (b"X",b"XX",bytes(range(256)),b"test"):
            self.assertAlmostEqual(sum(list(counts([prefix+bytes([j])]))[-1] for j in range(256)),1.,12)

    def test_kt(self):
        self.assertEqual(list(counts([b"xxy",b"xy"])),[1.5/129,.5/130,.5/129])
        seq = [bytes(x) for x in product(range(2),repeat=4)]
        self.assertEqual(len(encode(seq)),16*8)
        p = np.full((48,7),.25)
        result,_,_,values = route(p,np.full(16,3),seq,np.full((5,7),1/7))
        self.assertEqual(values.shape,(16,5))
        self.assertAlmostEqual(result[0][0],np.log(4.),13)


if __name__=="__main__":
    unittest.main()
