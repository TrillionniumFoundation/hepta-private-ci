"""Round-to-even grid, exact moments, signed updates and deletion impossibility."""
import unittest
import numpy as np
from threadpoolctl import threadpool_limits

from . import matrix as m


class MatrixTest(unittest.TestCase):
    def test_split_matches_exact_scalar_integer(self):
        rng=np.random.default_rng(837)
        for n,d in ((1,8),(77,19),(16384,6)):
            ticks=rng.integers(0,m.Q+1,(n,d),dtype=np.int64)
            ticks[:,0]=m.Q
            ticks[0,1:4]=[1,m.Q-1,4095]
            y=rng.choice((-1.,1.),n)
            with threadpool_limits(limits=1):
                gram,rhs=m.integer_moments(ticks/m.Q,y,False)
            np.testing.assert_array_equal(gram,ticks.T@ticks)
            np.testing.assert_array_equal(rhs,ticks.T@y.astype(np.int64))
            self.assertEqual(gram[0,0],n*m.Q*m.Q)

    def test_exact_binary(self):
        z=np.array([[0.,1.],[1.,1.],[0.,1.]])
        y=np.array([1.,1.,-1.])
        for a,b in zip(m.integer_moments(z,y,True),m.integer_moments(z,y,False),strict=True):
            np.testing.assert_array_equal(a,b)
        with self.assertRaises(ArithmeticError):
            m.form(z+.125,y,True,True)
        with self.assertRaises(ArithmeticError):
            m.form(z-.1,y,True)
        with self.assertRaises(ArithmeticError):
            m.form(z,y*0,True)

    def test_tie(self):
        batch=np.zeros((3,4,64))
        batch[:,3,0]=np.array([1,3,5])/m.Q
        np.testing.assert_array_equal(m.grid(batch,"zero")[:,0]*m.Q,[0,2,2])

    def test_update_includes_all_corrected_rows(self):
        rng=np.random.default_rng(3105)
        x=rng.integers(0,m.Q+1,(102,4,64))/m.Q
        x[:,:2]=rng.integers(0,2,(102,2,64))
        y=rng.choice((-1.,1.),102)
        after=x[5:].copy()
        after[7:9,3]=0
        with threadpool_limits(limits=1):
            for kind in m.KINDS:
                for mode in ("exact_delta","float_delta"):
                    before=m.fit(kind,mode,x,y)[0]
                    removed=((x,y),np.r_[0:5,12:14])
                    delta=m.fit(kind,mode,after,y[5:],before,removed,np.arange(7,9))
                    fresh=m.fit(kind,mode,after,y[5:])
                    tol=0 if before.exact else 1e-10
                    np.testing.assert_allclose(delta[0].gram,fresh[0].gram,atol=tol,rtol=0)
                    np.testing.assert_allclose(delta[0].rhs,fresh[0].rhs,atol=tol,rtol=0)
                    np.testing.assert_allclose(delta[1],fresh[1],atol=tol,rtol=0)
                    z=m.grid(after,kind)
                    residual=z@delta[1]-y[5:]
                    self.assertAlmostEqual(delta[2],residual@residual+m.RIDGE*(delta[1]@delta[1]),places=8)

    def test_aggregate_does_not_determine_removal(self):
        z=np.ones((2,1))
        a=np.array([1.,-1.])
        before=m.form(z,a,True)
        swapped=m.form(z,-a,True)
        np.testing.assert_array_equal(before.rhs,swapped.rhs)
        np.testing.assert_array_equal(before.gram,swapped.gram)
        first=before.combine(m.form(z[:1],a[:1],True),-1).solve()[0]
        second=swapped.combine(m.form(z[:1],-a[:1],True),-1).solve()[0]
        np.testing.assert_allclose(first,-second)
        self.assertLess(first[0],0.)
