from itertools import product
from random import Random
import unittest

if __package__:
    from .decision import select,simulate,oracle
else:
    from decision import select,simulate,oracle


def brute(trials,k,free):
    keys = set()
    for row in trials:
        pref = ()
        for x,y,p,g in row:
            pref += (x,)
            keys.add(pref)
            pref += (y,)
    best = (-1,0)
    for values in product((-1,0,1) if free else (-1,0),repeat=len(keys)):
        policy = dict(zip(keys,values))
        match = paid = 0
        feasible = True
        for row in trials:
            left = k
            pref = ()
            for x,y,p,g in row:
                pref += (x,)
                action = policy[pref]
                if action==-1:
                    left -= 1
                    paid += 1
                    feasible &= left>=0
                elif action!=y:
                    break
                pref += (y,)
            else:
                match += 1
        if feasible:
            best = max(best,(match,-paid))
    return [best[0],-best[1]]


class Actions(unittest.TestCase):
    def test_oracle(self):
        rng = Random(8722)
        for _ in range(22):
            cases = [[(rng.randrange(2),rng.randrange(2),0,rng.randrange(5))
                      for _ in range(2)] for _ in range(4)]
            for free in (False,True):
                self.assertEqual(oracle(cases,2,free),[brute(cases,n,free) for n in range(3)])
            for n in range(3):
                def key(g):
                    result,_ = simulate(cases,"gap",n,g)
                    return result["matched"],-result["paid"],-g
                self.assertEqual(select(cases,n),max(range(-1,5),key=key))

    def test_bill_after_failure(self):
        trials = [[(0,1,0,10),(1,1,0,0)]]
        row,_ = simulate(trials,"gap",1,0)
        self.assertEqual((row["matched"],row["paid"],row["after_miss"]),(0,1,1))
