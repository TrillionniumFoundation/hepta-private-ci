import unittest
import numpy as np

if __package__:
    from .train import assignment, projection
else:
    from train import assignment, projection


class SplitTests(unittest.TestCase):
    def test_every_task_once(self):
        for n in (5,11,50,114,115):
            m = np.stack([assignment(n,k) for k in range(5)])
            for i,expected in enumerate([3,1,1]):
                self.assertTrue(((m==i).sum(axis=0)==expected).all())
            self.assertEqual((m[0]==0).sum(),3*n//5)
            self.assertEqual((m[0]==2).sum(),n-4*n//5)
        with self.assertRaises(ValueError):
            assignment(50,5)

    def test_cross_event(self):
        rng = np.random.default_rng(7164)
        raw = rng.integers(0,2,(128,130),dtype=np.uint8)
        raw[:,64] = 1
        raw[::5,65:] = 0
        data = raw[:,1]*raw[:,75]
        u,info = projection(raw,np.eye(2)[data])
        self.assertEqual(info["pairs"][0],[1,75])
        got = np.maximum(raw@u,0)
        for j,(a,b) in enumerate(info["pairs"]):
            self.assertTrue(np.array_equal(got[:,j],raw[:,a]*raw[:,b]))
        self.assertEqual(sum(info["types"].values()),64)
        self.assertTrue(np.all(got[::5,0]==0))
