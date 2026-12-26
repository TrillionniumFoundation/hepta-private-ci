from heldout import action, unit, solve, gradient, np, json, Path, steps
import unittest
class TestInverse(unittest.TestCase):
    def test_gradient(self):
        rng=np.random.default_rng(1)
        x=rng.normal(size=(13,7))
        v=unit(rng.normal(size=13))
        d=action(v,x)
        a=unit(rng.normal(size=13))
        q=unit(rng.normal(size=13))
        def loss(u):
            return np.linalg.norm(action(u,x)-d)**2/2
        g=gradient(x,d,a)
        numeric=(loss(a+1.e-6*q)-loss(a-1.e-6*q))/(2.e-6)
        self.assertAlmostEqual(float(q@g),numeric,places=5)
        self.assertLessEqual(loss(steps(x,d,a)[128]),loss(a))
        w,alpha=solve(x,d)
        self.assertAlmostEqual(abs(v@w),1)
        self.assertAlmostEqual(alpha,6)
        with self.assertRaises(ValueError):
            unit(np.zeros_like(v))
    def test_saved(self):
        q=json.loads(Path(__file__).with_name('heldout.json').read_bytes())
        self.assertTrue(q['mask_known'] and q['bidirectional'])
        for t in q['results'].values():
            self.assertLess(t['estimated']['median'],.004)
            self.assertGreater(t['cross_layer']['median'],.5)
            self.assertLess(t['gd_128']['median'],.004)
            self.assertLess(abs(t['estimated_alpha']['median']-6),.001)
if __name__=='__main__':
    unittest.main()
