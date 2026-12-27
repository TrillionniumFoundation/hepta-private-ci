import unittest
import numpy as np
from .frontier import propagate,region


class FreeRunning(unittest.TestCase):
    def test_trees(self):
        rng = np.random.default_rng(177)
        for j in range(32):
            n = rng.integers(1,7,size=4)
            y = rng.integers(0,3,size=sum(n))
            prices = rng.integers(-3,4,size=(sum(n),4,4,4))
            votes = rng.integers(1,3,size=prices.shape)
            def decision(ix,p,l,g):
                return votes[ix,p,l,g],prices[ix,p,l,g]
            x,c,meta = propagate(n,y,3,decision)
            for t in np.arange(-4,4,.5):
                vals = np.zeros(4,np.int64)
                i = 0
                for steps in n:
                    p,l,g = 3,3,3
                    full = True
                    for _ in range(steps):
                        choice,margin = decision(i,p,l,g)
                        p = choice if margin>t else 0
                        if p:
                            l,g = p,0
                        else:
                            g = min(3,g+1)
                        vals[1:] += [p==y[i] and p!=0,p!=0 and y[i]==0,p==y[i]]
                        full &= p==y[i]
                        i += 1
                    vals[0] += full
                np.testing.assert_equal(c[np.searchsorted(x,t,side="right")-1],vals)

    def test_frontier(self):
        a = np.array([[199,1490,410,4730],[200,1389,426,4750],[202,1388,416,4216],[202,1390,600,4010]])
        self.assertEqual(region(a),dict(top=2,min_false=1,max_complete=1,first_pass=1,passes=1))
        self.assertEqual(region(a[2:])["passes"],0)
