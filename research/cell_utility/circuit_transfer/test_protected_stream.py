from itertools import combinations
import unittest
import numpy as np
import protected_stream as s
from stream_control import resilience


def snapshot(h):
    fields = [v.tobytes() for v in (h.raw,h.u,h.d,h.a,h.g,h.inv,h.c,h.h,*h.model[1])]
    return h.keys.copy(),h.owners.copy(),h.labels.copy(),h.edits,fields


class Stream(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(20261227)
        self.prior = rng.normal(size=(64,60))
        self.x = np.column_stack((rng.normal(size=(16,63)),np.ones(16)))
        self.old = self.x[-5:]
        self.q = rng.normal(size=(24,64))
        self.cache = s.ce.cache(self.old)
        self.h = s.Student(2*self.prior,self.cache,"schur")

    def test_reject(self):
        h = self.h
        h.add(1,0,self.x[0],0)
        h.add(2,0,self.x[0],0)
        start = snapshot(h)
        for op,args in ((h.remove,(4,0)),(h.remove,(1,8)),(h.remove,(True,0)),
                        (h.add,(1,0,self.x[0],0)),(h.add,(4,0,self.x[0],1)),
                        (h.add,(4,0,self.x[1],0)),(h.add,(1,1,np.ones(31),2)),
                        (h.add,(3,2,self.x[2],4)),(h.add,(1,3,self.x[2],60))):
            with self.assertRaises(ValueError):
                op(*args)
            self.assertEqual(snapshot(h),start)
        self.assertFalse(h.remove(1,0))
        self.assertEqual(h.edits,1)
        self.assertTrue(h.remove(2,0))
        self.assertEqual(h.dynamic_bytes(),0)

    def test_nonterminal_remove(self):
        for mode in s.MODES:
            h = s.Student(2*self.prior,self.cache,mode)
            for i in range(9):
                h.add(1,i,self.x[i],i)
            for i in (1,4,8,0,2,6,5,7):
                h.remove(1,i)
                ref = s.ce.build(self.x[h.keys],h.keys,self.prior,self.cache,"factor","solve")
                values = s.ce.scores(self.q,ref,"factor")
                self.assertLess(s.magnitude(s.ce.scores(self.q,h.model,"factor")-values),1e-8)
                self.assertNotIn(i,h.keys)

    def test_dependent_rows(self):
        h = self.h
        h.add(1,0,self.x[0],0)
        h.add(2,1,self.x[0],0)
        h.add(4,2,self.old[0],4)
        h.remove(1,0)
        self.assertLess(s.magnitude(s.ce.scores(self.old,h.model,"factor")-self.old@(2*self.prior)),1e-8)
        h.remove(4,2)
        h.remove(2,1)
        self.assertEqual(h.dynamic_bytes(),0)

    def test_minimum_removal(self):
        for gains in ([6,-1,1,2,-1,1,0],[0,0],[-3,2],[4,1,5,4,2]):
            r = resilience(gains)
            optimum = min(i for i in range(len(gains)+1)
                          if any(sum(gains)-sum(t)<=0 for t in combinations(gains,i)))
            self.assertEqual(optimum,r["deletion_to_nonpositive"])
