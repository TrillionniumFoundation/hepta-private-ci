import unittest
import numpy as np

from .safe_mix import limits, restrict, field, deletion, variants


class SharingTests(unittest.TestCase):
    def test_extreme(self):
        rng = np.random.default_rng(7394)
        shared = rng.standard_normal((4,15))
        x = rng.random((9,15))
        x *= np.sqrt(.75)/np.linalg.norm(x,axis=1)[:,None]
        ids = np.arange(9).repeat(32)
        z = rng.random((len(ids),15))
        z *= np.sqrt(.75)/np.linalg.norm(z,axis=1)[:,None]
        y = rng.integers(-4,5,(len(x),4))*.1
        finite, wide = limits(y,shared,x,ids,z)
        self.assertTrue(np.all(wide>=finite))
        for bound in (finite,wide):
            u,a = restrict(y,shared,x,bound)
            self.assertTrue(np.all((a>0)&(a<=1)))
            np.testing.assert_allclose(field(u,x,np.arange(len(x)),len(x)),y,atol=1.e-6)
            delta = field(u,z,ids,len(x))-y[ids]
            self.assertLessEqual(abs(delta).max(),.040001)

    def test_identity(self):
        x = np.eye(4)
        z = np.zeros((4,4))
        u,a = restrict(x,z,x,np.zeros(4))
        np.testing.assert_array_equal(a,np.ones(4))
        np.testing.assert_array_equal(u[:,:4],2*x)
        for theta in (0,-.1,.05,.1,np.nan):
            with self.assertRaises(ValueError):
                restrict(x,z,x,np.ones(4),theta)
        with self.assertRaises(ValueError):
            limits(z,x,-x,np.arange(4),x)

    def test_variants(self):
        self.assertEqual(list(deletion('abbc de')),['abc de','abc de'])
        a,b = variants(['abbc de','food'],64,deletion)
        self.assertEqual(a.tolist(),[0,1])
        self.assertEqual(b.shape,(2,64))
