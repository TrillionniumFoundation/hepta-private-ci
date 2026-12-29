"""Edge cases and one-step sharpness. No model files or network required."""
import itertools
import unittest
import numpy as np
from .advisory import origins,delayed,use_branch
from .boundary import effects,interval,by_repo
from .run import LOCK,freeze


class Boundaries(unittest.TestCase):
    def test_freeze(self):
        self.assertEqual(LOCK.read_bytes(),freeze())

    def test_tie(self):
        stamps = ["2020-01-01T00:00:%02dZ"%k for k in range(12)]
        np.testing.assert_array_equal(origins(stamps,0),[0,1,2,3])
        np.testing.assert_array_equal(origins(stamps,1),[-1,0,1,2])
        np.testing.assert_array_equal(origins(stamps,3),[-1,-1,-1,0])
        irregular = stamps[:9]+["2020-01-01T00:00:%02dZ"%k for k in (15,16,17)]
        np.testing.assert_array_equal(origins(irregular,3),[-1,1,1,1])

    def test_cold(self):
        p,u = delayed({"candidate":np.array([.25,.2])},np.array([True,False]),np.array([-1,0]))
        np.testing.assert_array_equal(u,[False,True])
        np.testing.assert_allclose(p["candidate"],[0.,.75])
        np.testing.assert_allclose(p["always"],[1.,1.])

    def test_only_past(self):
        success = np.array([0,1,1,1,0])
        weak = 1-success
        expected = [False,False,True,True,True]
        self.assertEqual(use_branch(success,weak,success).tolist(),expected)
        self.assertFalse(use_branch(success,success,success).any())
        for i in range(len(success)):
            altered = success.copy()
            altered[i:] = 1-success[i:]
            self.assertEqual(use_branch(success,weak,altered)[:i+1].tolist(),expected[:i+1])

    def test_exact_extrema(self):
        rows = np.array(list(itertools.product((0,1),repeat=3)))
        f,a,b = rows.T
        for c in (.05,.2,.5):
            bounds = effects(f,a,b,c).mean(axis=0)
            feasible = [((a-b)*(f-u-c)).mean() for u in itertools.product((0,1),repeat=len(f))]
            self.assertAlmostEqual(bounds[0],min(feasible))
            self.assertAlmostEqual(bounds[1],max(feasible))
            self.assertAlmostEqual(bounds[1]-bounds[0],bounds[2])
            self.assertLessEqual(bounds[0],0)
            self.assertGreaterEqual(bounds[1],0)

    def test_clusters(self):
        np.testing.assert_allclose(by_repo([10.,2.,3.],["a","a","b"]),[6.,3.])
        x = interval(np.zeros(28))
        self.assertEqual(x["ties"],28)
        self.assertEqual(x["median95"],[0.,0.])
        self.assertLess(x["family_mean95"][0],0)


if __name__=="__main__":
    unittest.main()

