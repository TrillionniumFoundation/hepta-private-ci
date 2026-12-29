import unittest
import numpy as np
from .experiment import edit,geometry,token_key


class Invariants(unittest.TestCase):
    def test_protection(self):
        keys,dual,g,_ = geometry(['hiking','bike','biking','bike rack'],60)
        initial = np.arange(16,dtype=float).reshape(4,4)*.02
        w = (initial@dual).astype(np.float32)
        y = np.array([-.3,.2,.1,0.])
        edit(w,keys[0],dual[0],y)
        expect = initial.copy()
        expect[:,0] = y
        np.testing.assert_allclose(w@keys.T,expect,atol=1.e-7)
        np.testing.assert_allclose(dual@keys.T,np.eye(4),atol=1.e-12)
        self.assertGreaterEqual(np.linalg.eigvalsh(g).min(),.249999999999)
        self.assertTrue(np.max(g-np.eye(4))>0)

    def test_inverse_diff(self):
        keys,dual,_,_ = geometry(['field','fields','field a','field b'],64)
        w = np.zeros((4,24),np.float32)
        y = np.ones(4)*.4
        edit(w,keys[0],keys[0],y,np.zeros(4))
        self.assertGreater(abs(w@keys[1]).max(),0)
        edit(w,keys[0],keys[0],np.zeros(4),y)
        np.testing.assert_allclose(w,0,atol=1.e-7)

    def test_collisions(self):
        keys,dual,_,_ = geometry(['a','b','c'],44)
        np.testing.assert_allclose(keys@dual.T,np.eye(3),atol=1e-12)
        self.assertTrue(np.array_equal(token_key('abc',1),token_key('xyz',1)))
        with self.assertRaises(ValueError):
            geometry(['a','b','c'],43)
