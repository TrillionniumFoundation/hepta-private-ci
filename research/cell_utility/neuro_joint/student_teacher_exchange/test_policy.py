from unittest import TestCase

from . import policies as u

np,m,a,k,b = u.np,u.m,u.a,u.k,u.b


class Decisions(TestCase):
    def test_dot(self):
        rng = np.random.default_rng(123)
        curves = rng.integers(0,b.l.SHORT*a.VALUES+1,size=(m.P,m.K,a.COUNT),dtype=np.int64)
        curves[0,:] = b.l.SHORT*a.VALUES
        weighted = curves*np.asarray(a.MARGINS,dtype=np.int64)
        values = rng.random((m.P,a.COUNT)).astype(k.F)
        weights = b.rounded(values/values.sum(axis=1,keepdims=True))
        weights[0] = 0
        weights[0,95] = k.SCALE
        got = u.amounts(weights,weighted)
        for j,row in enumerate(got):
            exact = [sum(x*y for x,y in zip(weights[j].tolist(),curve,strict=True)) for curve in weighted[j].tolist()]
            self.assertEqual(row,exact)

    def test_previous(self):
        rng = np.random.default_rng(9)
        codes = rng.choice(5,size=(m.P,m.N),p=[0.3,0.2,0.1,0.2,0.2])
        samples = rng.integers(0,b.l.SHORT*a.VALUES,size=(101,a.COUNT),dtype=np.uint32)
        tables = b.Curves(None,[np.arange(b.q.c.LIMIT)%101]*m.K,[np.arange(101)+4000]*m.K,
                          [np.roll(samples,i,axis=0) for i in range(m.K)])
        with k.library() as (fn,cc):
            known = codes[:,:m.B]
            words,probabilities,nearest = b.prefix(fn,known)
            prices,selected = b.select(tables,words,probabilities,nearest)
            (arms,half,fees),clock = u.select(tables,fn,known)
            self.assertTrue((prices==fees).all())
            for j,kind in enumerate((b.PEER,b.SOLO)):
                self.assertEqual(arms[:,j].tolist(),selected[kind]["arms"])
                self.assertEqual(arms[:,j+2].tolist(),nearest[kind])
            self.assertTrue((half.sum(axis=1)==m.WEIGHT).all())
            self.assertRaises(ArithmeticError,u.select,tables,fn,codes)
