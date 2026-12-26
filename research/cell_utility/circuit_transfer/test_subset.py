import unittest
import numpy as np

from subset import BOUND, WORK, program, reference


class Subsets(unittest.TestCase):
    def test_all_terms(self):
        rng = np.random.default_rng(127)
        w = rng.integers(-BOUND,BOUND+1,size=(2,24),dtype=np.int64)
        data = reference(w)
        self.assertEqual(len(data),WORK)
        table = np.frombuffer(data,"<u4").reshape(6,256)
        for g,v in enumerate(w.reshape(6,8)):
            for j,t in enumerate(table[g]):
                self.assertEqual(int(t)-8*BOUND,sum(z for i,z in enumerate(v) if j>>i&1))

    def test_boundaries(self):
        for value in (-BOUND,0,BOUND):
            w = np.full((2,24),value,np.int64)
            p = np.frombuffer(reference(w),"<u4").reshape(6,256)
            self.assertTrue((p[:,0]==8*BOUND).all())
            self.assertTrue((p[:,-1]==8*(value+BOUND)).all())
        with self.assertRaises(ValueError):
            reference(w+1)
        with self.assertRaises(ValueError):
            program(32)
