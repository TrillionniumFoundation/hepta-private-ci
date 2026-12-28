from unittest import TestCase
import numpy as np
from hint_frontier import boundary,counts


class Frontier(TestCase):
    def test_no_partial_ties(self):
        y=np.array([0,-1,1])
        a=np.array([0,0,0])
        v=np.array([5.,5.,1.])
        b=np.array([True,False,False])
        self.assertEqual(boundary(y,a,v,b),dict(right=0,wrong=0,unknown=0,gain=-1,cuts=3))
        with self.assertRaises(ValueError):
            boundary(y,a,np.full(3,np.nan),b)

    def test_bruteforce(self):
        rng=np.random.default_rng(2749)
        for n in range(1,71):
            y=rng.integers(-1,5,n)
            a=rng.integers(0,5,n)
            v=rng.integers(-5,6,n).astype(float)
            b=rng.random(n)>.4
            limit=counts(y,a,b)
            rows=[counts(y,a,v>=t) for t in (set(v)|{np.inf})]
            valid=[r for r in rows if r["wrong"]<=limit["wrong"] and r["unknown"]<=limit["unknown"]]
            best=max(valid,key=lambda r:(r["right"],-r["wrong"]-r["unknown"]))
            self.assertEqual(boundary(y,a,v,b),dict(**best,cuts=len(rows),gain=best["right"]-limit["right"]))
