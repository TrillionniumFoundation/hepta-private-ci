import unittest
import numpy as np
from constrained import Region
from infer import inputs, verified_model
from program import pick
from stem import SIZES


class ModelChecks(unittest.TestCase):
    def test_fixed_shape_and_active_variant(self):
        for size in SIZES:
            with self.subTest(size=size):
                m, c = (verified_model(size,k) for k in ('base','ci'))
                self.assertEqual(np.flatnonzero((m.head!=c.head).any(1)).tolist(),[8])
                self.assertEqual(m.d+1,m.head.shape[1])

    def test_state_shape_and_illegal_inputs(self):
        model = verified_model('compact')
        x = inputs(None)
        h,z = model.run(x)
        self.assertEqual(h.shape,(1,3,193))
        self.assertEqual(z.shape,(6,2,1,192))
        self.assertRaises(ValueError,model.run,x,z[:2])
        for v in (np.inf,np.nan,1.1):
            x[0,0,0]=v
            self.assertRaises(ValueError, model.run,x)

    def test_mask_and_abstain(self):
        scores = np.array([[.75,1,0,0],[.5,.5,0,0],[.8,.1,1,.8]])
        legal = np.array([[True,False,False,False],[True]*4,[False]*4])
        self.assertEqual(pick(scores,legal).tolist(),[0,4,4])
        self.assertRaises(ValueError,pick,scores,legal.astype(int))

    def test_trust_active_and_infeasible(self):
        h = np.array([[1.,0,0]],'f')
        k = np.array([[0,0,1.]],'f')
        x = np.array([[1.,.2,0]],'f')
        w = np.zeros((4,3),'f')
        for value in [.7,1.05]:
            rhs = np.array([[value,0.,0.,0.]])
            p,d=Region(h,k,x,rhs).solve(w,1000)
            if value<1:
                self.assertTrue(d['admitted'])
                self.assertLess(d['effective'],1000)
                self.assertLessEqual(np.linalg.norm(p),1)
                np.testing.assert_allclose(h@p.T,rhs,atol=1e-6)
                self.assertLess(np.linalg.norm(x@p.T),value)
            else:
                self.assertFalse(d['admitted'])
                np.testing.assert_equal(w,p)

    def test_memory_requires_an_explicit_clock(self):
        m=verified_model('compact')
        x=inputs(None)
        x[0,1:]=0
        y,_=m.run(x)
        q,_=m.run(x,reset_each=True)
        self.assertGreater(abs(m.predict(y)[0,-1,1]-m.predict(q)[0,-1,1]).max(),.05)


if __name__=='__main__':
    unittest.main()
