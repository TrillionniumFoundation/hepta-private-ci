from unittest import TestCase
import numpy as np
from .mass_bank import Bank


class Updates(TestCase):
    def test_witnesses(self):
        b = Bank(2,3)
        a = [3.,4.]
        self.assertTrue(b.receive("k",a,0,1))
        w = b.weights()
        self.assertFalse(b.receive("k",a,0,2))
        self.assertFalse(b.receive("k",a,0,2))
        with self.assertRaises(ValueError):
            b.receive("k",a,2,4)
        with self.assertRaises(ValueError):
            b.receive("k",[0,0],0,4)
        self.assertFalse(b.remove("k",1))
        self.assertFalse(b.remove("k",1))
        np.testing.assert_array_equal(b.weights(),w)
        self.assertTrue(b.remove("k",2))
        np.testing.assert_allclose(b.inv,np.eye(2)*4,atol=1e-12)
        self.assertEqual(len(b.items),0)
        with self.assertRaises(ValueError):
            b.decide(np.eye(2))

    def test_rebuild(self):
        r = np.random.default_rng(24)
        x = r.normal(size=(56,8))
        x = x/np.linalg.norm(x,axis=1)[:,None]
        b = Bank(8,5)
        live = set()
        for k in list(range(len(x)))+list(map(int,r.permutation(len(x)))):
            if k in live:
                live.remove(k)
                b.remove(k,1)
            else:
                live.add(k)
                b.receive(k,x[k],k%5,1)
            z = x[list(live)]
            y = (np.array(list(live),dtype=int)%5)
            rhs = (z.T@np.eye(5)[y])/np.sqrt(np.maximum(1,np.bincount(y,minlength=5)))
            target = np.linalg.solve(z.T@z+.25*np.eye(8),rhs)
            np.testing.assert_allclose(b.weights(),target,atol=1.e-12)
