from itertools import product
from unittest import TestCase

from . import kernel as k

np = k.np


def exact(rows,triples,balanced):
    n,d = rows.shape
    denominator = weight = 0
    output = np.zeros((n,d),dtype=np.int64)
    for values in triples:
        for assignment in product(range(3),repeat=n):
            if balanced and any(assignment.count(j)!=n//3 for j in range(3)):
                continue
            denominator += 1
            indices = [values[j] for j in assignment]
            prob = np.prod([rows[j,t] for j,t in enumerate(indices)])
            for j,t in enumerate(indices):
                output[j,t] += prob
            weight += prob
    return weight/denominator,output/weight


class Allocation(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = k.library()
        cls.fn,cls.info = cls.library.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.library.__exit__(None,None,None)

    def test_all(self):
        trials = np.asarray([[0,2,4],[1,3,4]],dtype=np.int32)
        for mode in (False,True):
            for users in (3,6,9):
                sample = np.random.default_rng(users).integers(0,6,size=(users,5))
                sample[:,4] = 4
                density,prob = exact(sample,trials,mode)
                observed,posterior = k.evaluate(self.fn,sample.astype(k.F)/5,mode,trials)
                self.assertAlmostEqual(float(observed)*5**users,density,places=8)
                self.assertLess(np.max(np.abs(prob-posterior)),1e-14)

    def test_symmetric(self):
        trial = np.asarray([[0,1,2]],dtype=np.int32)
        for mode in (False,True):
            z,prob = k.evaluate(self.fn,np.ones((48,3),dtype=k.F),mode,trial)
            self.assertAlmostEqual(float(z),1)
            self.assertLess(np.max(np.abs(prob-k.F(1)/3)),1e-14)

    def test_extreme(self):
        trial = np.asarray([[0,1,2]],dtype=np.int32)
        for mode in (False,True):
            z,prob = k.evaluate(self.fn,np.full((48,3),k.F("1e-64")),mode,trial)
            self.assertLess(abs(z/k.F("1e-3072")-1),1e-14)
            self.assertGreater(prob.min(),0)

    def test_compact(self):
        self.assertEqual(k.c.verify(),dict(words=58905,unused=6631,bits=16))
        self.assertRaises(ArithmeticError,k.c.pack,(31,0,0,0,0))
        self.assertRaises(ArithmeticError,k.c.unpack,b"")
