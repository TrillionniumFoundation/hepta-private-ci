import unittest
import numpy as np
from .solve import minimum
from .prompts import generate


class Continuum(unittest.TestCase):
    def test_interior_minimum(self):
        # -(1+r)/sqrt(1+r^2) has its minimum at r=1.
        m,r = minimum(np.array([-1.]),np.array([-1.]),0,1,0,1)
        self.assertAlmostEqual(float(m[0]),-2**.5)
        self.assertEqual(r[0],1)
        y,x = minimum(np.array([1.]),np.array([1.]),0,1,0,1)
        self.assertEqual(float(x[0]),.5)
        self.assertGreater(y[0],1.3)

    def test_rivals_against_dense_grid(self):
        rng = np.random.default_rng(12)
        z,d,e = rng.normal(size=(3,21,7))
        u,v = z@e.T,d@e.T
        a = (z*z).mean(-1,keepdims=True)+1e-5
        b = (d*z).mean(-1,keepdims=True)
        c = (d*d).mean(-1,keepdims=True)
        low,ratio = minimum(u,v,.125,a,b,c)
        sample = np.linspace(.5,1.5,2049)[:,None,None]
        actual = ((u+v*sample)/np.sqrt(a+2*b*sample+c*sample**2)+.125).min(0)
        self.assertTrue(np.all(low<=actual+1e-11))
        self.assertTrue(np.all((ratio>=.5)&(ratio<=1.5)))
        self.assertLess(float((actual-low).max()),.0001)

    def test_zero_slope(self):
        low,ratio = minimum(np.array([0.,1.,2.]),np.zeros(3),.25,4,0,0)
        np.testing.assert_array_equal(low,[.25,.75,1.25])
        np.testing.assert_array_equal(ratio,[.5,.5,.5])

    def test_templates(self):
        f = dict(tasks=[dict(prompt=str(k)) for k in range(6)],train_prefixes=["train"],
                 test_prefixes=["test"],dev_preservation=[],test_preservation=[])
        one,groups = generate(42,f)
        self.assertEqual(len(set(one)),48)
        self.assertEqual([len(v) for v in groups.values()],[288]*3)
        self.assertNotEqual(one,generate(43,f)[0])
