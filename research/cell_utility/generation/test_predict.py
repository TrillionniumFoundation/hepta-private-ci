import unittest
import numpy as np

from .counts import MODEL,update
from .data import BOS,END,VOCAB,indexes,project
from .predict import probabilities
from .study import compare


class Prediction(unittest.TestCase):
    def test_padded_history(self):
        panel = project([[(13,b"ab"),(14,b"c")],[(0,b"")]])
        expected = [(13,[]),(13,[97]),(13,[97,98]),(14,[]),(14,[99]),(0,[])]
        for ix,(topic,previous) in enumerate(expected):
            row = indexes(np.array(([BOS]*5+previous)[-5:]),topic)
            self.assertEqual(tuple(int(q) for q in row),tuple(int(d[ix]) for d in panel.ids))

    def test_probabilities(self):
        batch = project([[(6,b"ab"),(6,b"")],[(1,b"c")]])
        m = np.zeros(MODEL,dtype=np.int64)
        update(m,batch)
        sizes = m.sum(axis=1)
        for i in range(len(batch.answer)):
            ix = tuple(q[i] for q in batch.ids)
            p = probabilities(m,sizes,ix,np.arange(VOCAB),batch.decoy[i])
            for v in p.values():
                self.assertAlmostEqual(float(v.sum()),1.)
                self.assertGreater(float(v.min()),0.)
            j = batch.answer[i]
            self.assertAlmostEqual(p["unigram"][j],(m[0,j]+1/256)/(len(batch.answer)+VOCAB/256))
        self.assertEqual(m[0,END],3)
        changed = probabilities(m,sizes,batch.ids,batch.answer,batch.ids[-1])
        self.assertTrue(np.array_equal(changed["primary"],changed["shifted"]))

    def test_paired(self):
        a = np.ones(30)
        tests = compare(dict(five=2*a,primary=a,shifted=a),9)
        self.assertTrue(tests["five"]["passed"])
        self.assertFalse(tests["shifted"]["passed"])
