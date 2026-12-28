"""Small exhaustive proof checks, a law-selection counterexample and old-panel verification."""
from collections import Counter
from decimal import ROUND_CEILING, ROUND_FLOOR
from fractions import Fraction as Q
from itertools import combinations_with_replacement
from math import prod
import unittest

from root_sign_bounds import BETS, envelope, extremal, inputs, produce
from root_sign_integer import displaced


def evidence(a,u,b):
    return prod((1-b+b*(x+2)/(u+2))**k for x,k in a)


def cvar(distribution,alpha):
    return min(t+sum(max(0,x-t)*w for x,w in distribution.items())/alpha for t in distribution)


class SignBounds(unittest.TestCase):
    def test_all_small_panels(self):
        # Intermediate payoffs prevent the extremal construction from being tautological.
        samples = (Q(-2),Q(-1),Q(-1,3),Q(0),Q(1,4),Q(1),Q(2))
        total = 0
        for n in range(1,7):
            for row in combinations_with_replacement(samples,n):
                p,m = sum(x>0 for x in row),sum(x<0 for x in row)
                mean = sum(row)/n
                atoms = extremal(n,p,m,mean)
                self.assertEqual(dict(atoms),displaced(p,m,n,mean))
                for b in BETS:
                    u = Q(1,10000)
                    self.assertLessEqual(evidence(atoms,u,b),evidence(Counter(row).items(),u,b))
                    total+=1
        self.assertEqual(total,12005)

    def test_directed_rounding(self):
        v = extremal(8,4,2,Q(1,6))
        for u in (Q(-1),Q(0),Q(1,10000),Q(1,2),Q(7,4)):
            actual = sum(evidence(v,u,b) for b in BETS)/len(BETS)
            self.assertLessEqual(Q(envelope(v,u,ROUND_FLOOR)),actual)
            self.assertGreaterEqual(Q(envelope(v,u,ROUND_CEILING)),actual)

    def test_invalid(self):
        for args in ((3,2,2,0),(0,0,0,0),(3,1,1,Q(2,3)),(3,1,1,Q(-2,3)),
                     (3,0,0,1),(3,3,0,0),(2,0,2,0),(1,True,0,1),(1,1,0,1.0)):
            with self.assertRaises(ValueError):
                extremal(*args)

    def test_root_transfer_cvar(self):
        # Losses outside the changed root can have larger support than +/-1.
        for a in range(4):
            for b in range(4):
                old = {-3:Q(a,12),-1:Q(3,12),1:Q(9-a-b,12),5:Q(b,12)}
                for atom in range(10-a-b):
                    fresh = {**old,1:old[1]-Q(atom,12),-1:old[-1]+Q(atom,12)}
                    for n in range(1,21):
                        self.assertLessEqual(cvar(fresh,Q(n,20)),cvar(old,Q(n,20)))

    def test_state_conditioned_switching(self):
        x = ((Q(-1),Q(2)), (Q(2),Q(-1)))
        for k in range(11):
            w = Q(k,10)
            self.assertEqual(sum(w*a+(1-w)*b for a,b in x)/2,Q(1,2))
        self.assertEqual(sum(min(row) for row in x)/2,-1)

    def test_all_arms_recomputed(self):
        source = inputs()
        output = produce()
        for (law,name),(mean,_) in source.items():
            record = output["rows"][name]["laws"][law]
            self.assertEqual(record["next_fail_units"],record["pass_units"]+1)
            self.assertLessEqual(Q(record["pass_units"],output["scale"]),mean)
            self.assertGreaterEqual(Q(record["pass_lower"]),10000)
            self.assertLess(Q(record["fail_upper"]),10000)


if __name__=="__main__":
    unittest.main()
