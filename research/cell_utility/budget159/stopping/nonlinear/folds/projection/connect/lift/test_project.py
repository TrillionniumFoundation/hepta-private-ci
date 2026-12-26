import unittest
import numpy as np
from .project import logits,matrix,run


class Projection(unittest.TestCase):
    def test_lift(self):
        rng = np.random.default_rng(816)
        table = np.eye(16)
        ids = [7,4,6,13]
        direction = table[ids].sum(axis=0)
        p = matrix(table,ids,direction)
        s = rng.normal(size=(100,len(ids)))-10
        h = rng.normal(size=(100,16))
        a,b = run(h,s,p,True)
        np.testing.assert_allclose(a[:,ids],s)
        np.testing.assert_allclose(a[:,0],h[:,0])
        np.testing.assert_array_equal(logits(b,table).argmax(axis=1),np.array(ids)[s.argmax(axis=1)])
        np.testing.assert_array_equal(run(h,None,None,False)[1],h)
        with self.assertRaises(ValueError):
            run(h,s,p,1)
        with self.assertRaises(ValueError):
            matrix(table,[1,1],direction)
        with self.assertRaises(ValueError):
            matrix(table,ids,table[2])
