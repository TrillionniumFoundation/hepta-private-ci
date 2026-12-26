from unittest import TestCase

from . import direct as d,test_count as old


class IntervalCensus(TestCase):
    def test_all(self):
        params = ((7,5,4,3,13,4),(9,8,7,6,10,0))
        rows,_,_ = d.verify(7,params)
        for bins,row in zip(rows,params,strict=True):
            w,t = old.parameters(row)
            self.assertEqual([list(x[:2]) for x in bins],old.oracle(old.brute(w,t,7),7))

    def test_equivalence(self):
        params = d.first.real()
        one,_,_ = d.verify(128,params)
        two,_,_ = d.first.compile_and_run(128,params)
        for a,b in zip(one,two,strict=True):
            self.assertEqual([list(x[:2]) for x in a],[x[:2] for x in b])
