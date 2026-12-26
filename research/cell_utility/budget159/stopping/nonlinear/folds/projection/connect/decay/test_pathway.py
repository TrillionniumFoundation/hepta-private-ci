from pathlib import Path
import sys
import unittest
import numpy as np

if __package__:
    from .pathway import PENALTIES,dense,path,pick
else:
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from pathway import PENALTIES,dense,path,pick


class PathTest(unittest.TestCase):
    def test_rank_and_scaling(self):
        for n,h,m in [(10,1,100),(8,7,2),(19,11,500)]:
            gen = np.random.default_rng(n)
            x = gen.integers(0,2,size=(m,n)).astype(float)
            x[:,-1] = x[:,0]
            g = x.T@x
            r = x.T@gen.normal(size=(m,4))
            fits = path(g,r,h)
            self.assertEqual(len(fits),len(PENALTIES))
            for fit,direct in zip(fits,dense(g,r,h),strict=True):
                np.testing.assert_allclose(fit,direct,rtol=0,atol=1.e-10)
            sizes = [np.linalg.norm(w[-h:]) for w in fits]
            self.assertTrue(all(a<=b+1.e-11 for a,b in zip(sizes,sizes[1:])))

    def test_bad(self):
        for h in [0,3,4,-1]:
            with self.assertRaises(ValueError):
                path(np.eye(3),np.ones((3,2)),h)
        with self.assertRaises(ValueError):
            path(np.diag([3,-1]),np.ones((2,2)),1)

    def test_rule(self):
        seq = [(1,6,8),(2,5,10),(2,6,9),(2,6,9),(1,9,9)]
        rows = [dict(exact=a,selected=b,correct=c) for a,b,c in seq]
        self.assertEqual(pick(rows),dict(main=2,accuracy=1))
        self.assertEqual(pick(rows[:2]),dict(main=0,accuracy=1))
