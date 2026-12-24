import unittest
import numpy as np
from .probability import levels,build,evaluate,layout_size,nonadditive,removed
from ..teachers.fit import table
from ..suffix import suffix,merge
from .study import bootstrap


class Estimates(unittest.TestCase):
    def setUp(self):
        self.parts = [table([[b'ab'],[b'ac'],[b'ab']]),table([[b'ad'],[b'ab']])]
        self.total = merge(self.parts)

    def test_retraction(self):
        m = nonadditive(self.parts,self.total)
        self.assertEqual(m[5],0)
        self.assertGreater(m[4],0)
        for i,value in enumerate([6,9]):
            self.assertEqual(removed(self.parts,self.total,i),value)

    def test_distinct(self):
        data = levels(self.total)
        for j in range(5):
            ids,mass = data[j]
            raw = suffix(self.total[0],j+1)
            expected = np.unique(raw)
            k,n = np.unique(suffix(expected,j),return_counts=True)
            np.testing.assert_array_equal(ids,k)
            np.testing.assert_array_equal(mass,n)

    def test_full_mass_and_unseen(self):
        h = np.r_[self.total[0]>>9,0,17]
        q = h[:,None]*512+np.arange(257)
        for kn in [True,False]:
            model = build(levels(self.total,kn))
            self.assertGreater(layout_size(model),257*8)
            for d in (.5,.75,.9,None):
                for p in evaluate(model,q.ravel(),d):
                    self.assertTrue(np.all(p>0))
                    np.testing.assert_allclose(p.reshape(q.shape).sum(axis=1),1.)
            for bad in (0,1,-1):
                with self.assertRaises(ValueError):
                    evaluate(model,q.ravel(),bad)

    def test_pair_resample(self):
        v = dict(R=np.ones(17)*.992,KN=np.ones(17),G=np.ones(17))
        z = bootstrap(v,True,24122726)
        self.assertTrue(z['R']['passed'])
        self.assertFalse(z['G']['passed'])
        self.assertEqual(set(bootstrap(v,False,0)),{'R'})
