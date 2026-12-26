import unittest
import numpy as np

from bridge_clock import singles, factor, trajectory


class Clock(unittest.TestCase):
    def test_anchored_stream(self):
        rng = np.random.default_rng(32)
        z,x = [rng.integers(0,2,size=(n,24)).astype(float) for n in (73,139)]
        z[:,1] = z[:,0]
        w = factor(4*np.eye(24)+z.T@z,z.T@rng.choice([-1.,1.],len(z)))
        y = rng.choice([-1.,1.],len(x))
        a = 4*np.eye(24)+z.T@z/16
        checks,times = singles(z,x,y,w[:,None],a)
        self.assertEqual(len(times),3)
        for k in ("8","128","139"):
            self.assertLess(checks[k]["gradient"],1e-10)
            for item in checks[k]["methods"].values():
                self.assertLess(item["residual"],1e-7)
        self.assertEqual(trajectory(a,w,x,y,"factor"),trajectory(a,w,x,y,"inverse"))
        with self.assertRaises(ValueError):
            trajectory(a,w,x,y,"invalid")
