import unittest
import numpy as np
from .fields import compile_field, decide, signals, traces, project, compact
from .lexicon import EDITS
from .score_sequence import evaluate


class Tests(unittest.TestCase):
    def test_writes(self):
        v,d = compile_field()
        w = d[0].copy()
        for i,(c,_) in enumerate(EDITS,1):
            prev = w.copy()
            w += d[i]
            self.assertTrue(np.array_equal(np.flatnonzero((prev!=w).any(axis=0)),[c]))
        self.assertTrue(np.array_equal(w,d.sum(axis=0)))
        for r in d[:0:-1]:
            w -= r
        self.assertTrue(np.array_equal(w,d[0]))

    def test_query(self):
        texts = ['...', 'FREEZE', 'flour', 'octane', 'airfare', 'oil']
        v,d = compile_field()
        x = signals(traces(texts,v,d)[-1])
        self.assertTrue(np.array_equal(x[:, -1],np.repeat(x[:1,-1],len(x),axis=0)))
        np.testing.assert_allclose((x*x).sum(axis=2),16)
        np.testing.assert_array_equal(decide(compact(x)),[0,1,2,3,4,0])
        np.testing.assert_array_equal(signals(traces(texts[::-1],v,d)[-1])[::-1],x)

    def test_veto(self):
        out = decide(np.array([[1,1,0,0],[.15,.13,.01,0],[0,0,0,.13],[0,0,.16,0]]))
        np.testing.assert_array_equal(out,[0,0,0,3])
        with self.assertRaises(ValueError):
            decide(np.array([[0,0,0,np.nan]]))
        with self.assertRaises(ValueError):
            evaluate(np.zeros((60,1)),{},None,None,None)

    def test_temporal_subspace(self):
        for size in ('0.1B','0.5B','1B'):
            w = project(size)
            expected = (.36**2+.64**2)*64/w.shape[1]*np.eye(4)
            np.testing.assert_allclose(w@w.T,expected,atol=3e-8)
