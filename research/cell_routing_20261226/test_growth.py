import itertools
import unittest

import numpy as np

from grow_routes import classify, compose, fit_tables, infer_missing, joint
from growth_world import active


class TestComposition(unittest.TestCase):
    def test_two_probes_are_observationally_equal(self):
        def reference(x):
            return (x[:,0]+x[:,4]+x[:,5])%4
        def shifted(x):
            return (reference(x)+np.all(x[:,[0,4,5]]!=0,axis=1))%4
        x,y = active(reference)
        x2,y2 = active(shifted)
        self.assertTrue(np.array_equal(x,x2) and np.array_equal(y,y2))
        self.assertEqual(x.shape,(43,8))
        p = fit_tables(x,y)
        self.assertTrue(np.array_equal(p["ids"],[0,4,5]))
        test = np.zeros((64,8),int)
        test[:,[0,4,5]] = np.indices((4,4,4)).reshape(3,-1).T
        pred = classify(p,"compiled",test)
        self.assertTrue(np.array_equal(pred,reference(test)))
        self.assertEqual(int((pred!=shifted(test)).sum()),27)

    def test_dual(self):
        x = np.random.default_rng(28).integers(0,4,size=(11,8))
        groups = []
        for n in range(1,4):
            for subset in itertools.combinations(range(8),n):
                code = x[:,subset] @ (4**np.arange(n))
                groups.append(np.eye(4**n)[code])
        explicit = np.column_stack(groups)
        self.assertTrue(np.array_equal(joint(x,x),explicit@explicit.T))

    def test_conflicting_transfer(self):
        # Two columns agree in row 0, yet produce different responses in row 1.
        tab = np.array([[0,0,1,3],[0,1,2,3],[2,3,1,2],[3,1,2,2]]).ravel()
        self.assertIsNone(infer_missing(tab,2))
        self.assertIsNone(compose([1,4],np.full(16,-1,int)))

    def test_missing_falls_back(self):
        x = np.zeros((6,8),int)
        y = np.full(6,2)
        p = fit_tables(x,y)
        self.assertNotIn("origin",p)
        other = x+2
        self.assertTrue(np.all(classify(p,"compiled",x)==2))
        self.assertTrue(np.all(classify(p,"compiled",other)==0))


if __name__=="__main__":
    unittest.main()
