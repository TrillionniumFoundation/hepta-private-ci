from itertools import permutations,product
from fractions import Fraction as F
from unittest import TestCase
from .risk import (Distribution,LAWS,risk,shift,synchronization,prior)
from .ledger import cross
from .clock import clock


def brute(cases,law,owner,amount,pre):
    trials = []
    if law=="stratified":
        for groups in product(*(permutations(v) for v in cases)):
            seen = tuple(j for data,n in zip(groups,amount,strict=True) for j in data[:n])
            trials.append((seen,groups[owner][amount[owner]]))
    else:
        labels = tuple(j for g in cases for j in g)
        draws = sum(amount)+1
        iterator = permutations(labels,draws) if law=="pooled" else product(labels,repeat=draws)
        trials = [(row[:-1],row[-1]) for row in iterator]
    h,n,a = pre
    def loss(record):
        seen,y = record
        p = [(F(a*z,n)+seen.count(k))/(a+len(seen)) for k,z in enumerate(h)]
        return sum((v-int(y==j))**2 for j,v in enumerate(p))
    return sum(map(loss,trials),F(0))/len(trials)


class Test(TestCase):
    def test_enumerate(self):
        for whole in (((0,0,1),(2,1)),((2,),(),(0,0)),((1,),)):
            rows = [[a.count(j) for j in range(3)] for a in whole]
            for law in LAWS:
                model = Distribution(rows,law)
                for c,group in enumerate(whole):
                    for counts in product(*(range(len(v)+1) for v in whole)):
                        if counts[c]>=len(group):
                            continue
                        cases = model.exposure(c,counts)
                        earlier = model.exposure(c,tuple(v if k==c else 0 for k,v in enumerate(counts)))
                        for cap in (0,8):
                            p = prior((10,3,1),cap)
                            self.assertEqual(F(*risk(p,cases)),brute(whole,law,c,counts,p))
                            if law!="stratified":
                                cross(p,model,earlier,cases)

    def test_examples(self):
        # Zero shift after an exact prior. Adding noisy observations can hurt.
        self.assertLess(F(*synchronization(8,0,1,0,1)),0)
        self.assertGreater(F(*synchronization(8,9,10,0,1)),0)
        self.assertEqual(F(*synchronization(8,4,16,0,1)),0)
        self.assertGreater(F(*shift(8,32,2,0,1)),0)
        self.assertLess(F(*shift(8,32,2,1,0)),0)
        self.assertEqual(F(*shift(8,32,0,1,1)),0)

    def test_exclusion(self):
        for law in LAWS:
            d = Distribution([(1,2,3),(0,0,0)],law)
            with self.assertRaises(ValueError):
                d.exposure(0,(6,0))
            with self.assertRaises(ValueError):
                d.exposure(1,(0,0))

    def test_clock(self):
        keys = [[(str(j),"2024-05-14") for j in range(n)] for n in (8,9,0,0,0,0,0,0)]
        taps,v = clock(keys,"fixed")
        self.assertEqual(taps[-1][2],(8,8,0,0,0,0,0,0))
        self.assertEqual(v["stats"]["released"],16)
        self.assertEqual(v["stats"]["after_last_barrier"],1)
        self.assertEqual(v["stats"]["used_pairs"],8)
        self.assertEqual(v["stats"]["never_used"],8)
        _,empty = clock([r[:8] for r in keys],"fixed")
        self.assertEqual(empty["stats"]["used_at_least_once"],0)
        self.assertEqual(empty["stats"]["never_used"],16)
