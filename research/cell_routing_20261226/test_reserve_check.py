from unittest import TestCase
import numpy as np

from reserve_check import best,events
from reserve_gate import calibrate


class Frontier(TestCase):
    def test_oracle_agrees_at_all_group_ends(self):
        g=np.random.default_rng(390)
        count=0
        for _ in range(200):
            y=np.r_[g.integers(-2,2,17),-1,-2,0]
            z=g.integers(-7,7,len(y))*.125
            called=g.random(len(y))<=.5
            a,b=g.integers(0,2,(2,len(y)))
            oracle=best(z,events(y,a,b),called)
            rule=calibrate(y,dict(adaptive=a,bp=b),called,z)
            self.assertEqual(None if oracle is None else oracle[-1],rule["cut"])
            count+=oracle is not None
        self.assertGreater(count,0)

    def test_no_new_unknown_capacity(self):
        y=np.array([0,0,-1,-2])
        v=np.zeros_like(y)
        rows=events(y,v,v)
        old=np.array([True,False,False,False])
        self.assertIsNone(best(np.array([.6,.6,.6,.1]),rows,old))
        self.assertEqual(best(np.array([.6,.6,.5,.1]),rows,old)[0],1)
