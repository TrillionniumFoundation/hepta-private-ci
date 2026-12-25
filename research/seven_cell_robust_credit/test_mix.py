"""Observable-time tests, exact rounding, and worst-case mass checks."""
from fractions import Fraction as F
from itertools import product
import unittest

from coupled_int import Q
from lineage import slots
from lineage_reach import reachable
from mix_credit import K,R,INIT,DEN,RADII,exact,mean,series,quantize,decode


class Tests(unittest.TestCase):
    def test_ceiling(self):
        for v in product((-R,-1,0,1,R),repeat=3):
            m,y,p=v
            raw=F(INIT)*(1+F((m-y)*(m-p),DEN))
            out=exact(INIT,m,y,p)
            self.assertTrue(out-1<raw<=out)

    def test_worst_mass(self):
        # Bernoulli applied to (1-r)^n and (1+r) <= 1/(1-r).
        n=4096
        upper=(K*INIT+n*K)/(1-F(n,8*R))
        self.assertLess(upper,2*DEN)
        self.assertLess((2*DEN-1)*(DEN+4*R*R)+DEN-1,1<<64)

    def test_delayed_prefix(self):
        seq=[(-1)**t*((1234567*t)%(4*Q)) for t in range(21)]
        p=[[z+i*5000000-Q for i in range(K)] for z in seq]
        alt=[-x for x in seq]
        for delay in (1,4):
            ref=series(seq,p,delay,RADII[1],exact)[3]
            for t in range(len(seq)-delay):
                changed=seq[:t+1]+alt[t+1:]
                pred=p[:t+1]+[list(reversed(a)) for a in p[t+1:]]
                self.assertEqual(series(changed,pred,delay,RADII[1],exact)[3][:t+1],ref[:t+1])

    def test_all_experts_equivalent(self):
        seq=[0,0,Q,Q,2*Q,3*Q,4*Q]
        p=[[y]*K for y in seq]
        for delay in (1,4):
            means,individual,audit,values=series(seq,p,delay,RADII[0],exact)
            self.assertEqual(len(set(means+individual)),1)
            self.assertEqual(len(values),len(seq)-delay)
            self.assertTrue(all(row[1]==K*INIT for row in audit["lanes"]))

    def test_grid_identity(self):
        for r in RADII:
            span=min(R,4*Q*R//r)
            for v in range(-span,span+1,141):
                self.assertEqual(quantize(decode(v,0,r),r),v)
        self.assertEqual(mean([-1,0],[1,1]),0)
        self.assertEqual(mean([0,1],[1,1]),0)

    def test_slots(self):
        for i in range(16):
            indices=slots(i)
            self.assertEqual(len(set(indices)),8)
            self.assertEqual(indices[0],0)
            self.assertTrue(all(0<=k<=21 for k in indices))

    def test_erased_future(self):
        item={k:[[1]*6]*2 for k in range(16)}
        def edge(p,q,a,b,h):
            return 1<<q if min(a,b)>=h and (p^q).bit_count()<=1 else 0
        self.assertEqual(reachable(edge,[item,item],1),[0,0])


if __name__=="__main__":
    unittest.main()
