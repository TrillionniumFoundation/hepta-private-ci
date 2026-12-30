import itertools
import math
import unittest

import numpy as np

if __package__:
    from . import risk_selector as r
    from . import risk_order
else:
    import risk_selector as r
    import risk_order


class Selector(unittest.TestCase):
    def test_uniformized_events(self):
        for i,j in itertools.product((0,1),repeat=2):
            for b,desired in ((.7,[0,1,0]),(.3,[.5,0,.5]),(.5,[.5,0,.5])):
                choose = r.choose(i,j,b,.5,.5,1)
                g = choose["gamma"]
                self.assertEqual(choose["only_first"]+g,.5)
                self.assertEqual(choose["only_second"]+g,.5)
                # Total mass of null events is gamma for unit uniformization.
                support = np.zeros(3)
                for a,c,p in [(1-i,j,.5-g),(i,1-j,.5-g),(1-i,1-j,g),(i,j,g)]:
                    support[1+a-c]+=p
                np.testing.assert_array_equal(support,desired)

    def test_domain_and_preference(self):
        self.assertEqual(r.choose(1,0,.6,.5,.5,1)["regime"],"same")
        self.assertEqual(r.choose(1,0,.6,.5,.5,2)["regime"],"opposite")
        self.assertEqual(r.choose(1,0,.6,.5,.5,1,.1)["regime"],"opposite")
        for bad in [(-1,0,.1,.2,.5,1),(0,0,-1.,.1,.5,1),(0,1,.1,.2,.5,3),
                    (0,1,.1,.2,r.LIMIT+.001,1),(0,1,float("nan"),.5,.5,1)]:
            with self.assertRaises(ValueError):
                r.choose(*bad)

    def test_short_horizon_bound(self):
        e = math.exp(-r.H*r.LIMIT)
        self.assertAlmostEqual(e/2,1-e)
        for t in np.linspace(0,r.LIMIT,51,endpoint=False):
            self.assertGreater(.5*math.exp(-r.H*t),1-math.exp(-r.H*t))

    def test_continuous_bounds(self):
        coarse = r.success_bounds(32)
        refined = r.success_bounds(1024)
        self.assertGreater(refined["success"][0],coarse["success"][0])
        self.assertLess(refined["success"][1],coarse["success"][1])
        fixed = risk_order.ranking()
        self.assertGreater(refined["success"][0],fixed["opposite_success_interval"][1])
        self.assertLess(refined["success"][1]-refined["success"][0],.00014)

    def test_infeasible_bound(self):
        a=r.choose(0,0,.05,.9,.5,1)
        self.assertLess(a["reach_high"],0)
        self.assertGreater(r.choose(0,0,.05,.9,.5,2)["reach_low"],0)


if __name__=="__main__":
    unittest.main()
