import unittest
import numpy as np
from .gates import accepts,features,fit,phrases,trusted


class Gate(unittest.TestCase):
    def test_structure(self):
        w = (17,16,11,54,11)
        def good(*values):
            return accepts([1,*(259+j for j in values),511],w,15)
        self.assertTrue(good(16,33,35))
        self.assertTrue(good(2,19,34,36,98,105))
        self.assertFalse(good(2,19,34,36,98,106,107))
        self.assertFalse(good(16,16,33,35))
        self.assertFalse(good(16,33,35,98))
        self.assertFalse(good(15,32,33,36))
        self.assertFalse(good(2,19,34,35,98,105))
        self.assertTrue(trusted(True,True))
        for value in (None,1,[],np.bool_(True),"yes",False):
            self.assertFalse(trusted(value,True))
            self.assertFalse(trusted(True,value))

    def test_partition(self):
        self.assertEqual(len(set(phrases(True)+phrases(False))),64)
        x = np.array([[5.,2.],[4.,.1]])
        w = fit(x,-x)
        self.assertTrue(np.all(features(x)@w>0))
        self.assertTrue(np.all(features(-x)@w<0))
        np.testing.assert_allclose(w,fit(x,-x,(-x,-x)),atol=1e-11)
        with self.assertRaises(ValueError):
            features(x*0.)
