from unittest import TestCase

import numpy as np

from ..delayed_mix.replay import MODES
from ..window_gate.kernel import M,formula
from ..window_gate.scoring import evaluate as old
from .kernel import compare,examples,scalar
from .scoring import evaluate
from .session import BatchedWindow,Benchmark


class HostReference:
    @staticmethod
    def convert(p,q,b):
        return scalar(p,q,b,formula)


class Checks(TestCase):
    def test_ties(self):
        for x,b in examples():
            p,q = x.T
            s,costs,fallback,clip = HostReference.convert(p,q,b)
            self.assertLessEqual(int(costs.max()),b)
            self.assertGreaterEqual(int(costs.min()),-M)
            if not b:
                np.testing.assert_array_equal(s.view("<u8"),q.view("<u8"))
                self.assertEqual((fallback,clip),(len(q),0))
        a = HostReference.convert(np.array([.1]),np.array([0.]),0)
        b = HostReference.convert(np.array([.1]),np.array([-0.]),0)
        with self.assertRaises(ValueError):
            compare(a,b)

    def test_schedules(self):
        rng = np.random.default_rng(2412915)
        ids = np.repeat(np.arange(9),rng.integers(1,12,9))
        x = rng.random((len(ids),3))
        y = rng.integers(0,2,len(ids))
        bench = Benchmark(HostReference(),formula)
        for order in ("forward","reverse"):
            for mode in MODES:
                a = evaluate(bench,x,y,ids,order,mode)
                b,_ = old(formula,x,y,ids,order,mode)
                self.assertEqual(a,b)
        t = bench.summarize()
        self.assertEqual(t["tasks"],9*8)
        self.assertEqual(t["rows"],len(y)*8)

    def test_expiry(self):
        bench = Benchmark(HostReference(),formula)
        b = BatchedWindow(bench)
        for i in range(5):
            b.issue(i,np.array([[0.,1.,.5]]))
        with self.assertRaises(ValueError):
            b.acknowledge(0,np.ones(1))
        b.check_state()
