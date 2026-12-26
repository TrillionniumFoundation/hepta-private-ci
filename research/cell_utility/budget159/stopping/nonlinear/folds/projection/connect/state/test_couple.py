import unittest
import numpy as np

if __package__:
    from .couple import aggregate,stats,solve,predict
else:
    from couple import aggregate,stats,solve,predict


class Coupled(unittest.TestCase):
    def test_operator(self):
        for n,d,k in [(30,9,3),(2,11,4),(11,1,2)]:
            gen = np.random.default_rng(n)
            x = gen.integers(0,2,(n,d))
            role = gen.integers(0,2,n)
            y = np.eye(k)[gen.integers(0,k,n)]
            g,r = stats(x,role,y)
            w = solve(g,r,"coupled")
            np.testing.assert_allclose(w,solve(g,r,"explicit"),rtol=0,atol=1.e-13)
            z = np.column_stack((x,x*(role==0)[:,None],x*(role==1)[:,None]))
            oracle = z@np.linalg.solve(z.T@z+4*np.eye(z.shape[1]),z.T@y)
            np.testing.assert_allclose(predict(x,role,w),oracle,atol=1.e-13,rtol=0)
            first = (w[0]+w[1])/3
            self.assertTrue(np.allclose(g@w+4*(w-first),r))

    def test_empty_role(self):
        x = np.eye(4)
        a = stats(x,np.zeros(4,int),x)
        w = solve(*a,"coupled")
        self.assertTrue(np.allclose(w[0],2*w[1]))
        self.assertFalse(solve(*a,"independent")[1].any())
        u,v = solve(*a,"shared")
        self.assertTrue(np.array_equal(u,v))

    def test_add_and_input(self):
        x = np.eye(6)
        r = np.arange(6)%2
        pieces = [stats(x[g],r[g],x[g]) for g in np.array_split(np.arange(6),3)]
        for p,q in zip(stats(x,r,x),aggregate(pieces),strict=True):
            np.testing.assert_array_equal(p,q)
        for bad in (r+1,r-.1,r[:,None]):
            with self.assertRaises(ValueError):
                stats(x,bad,x)
        with self.assertRaises(ValueError):
            solve(*pieces[0],"unknown")
