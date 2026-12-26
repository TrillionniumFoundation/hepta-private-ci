from fractions import Fraction as F
from unittest import TestCase

from . import prior as p

m,np = p.m,p.np


class Posterior(TestCase):
    def test_likelihood(self):
        for h in ((32,0,0,0,0),(0,0,0,0,32),(11,9,3,1,8)):
            raw = p.relative(h)
            for k in p.RANGE:
                ref = F(1)
                for n,code in zip(h,m.x.ALPHABET,strict=True):
                    ratio = m.x.a.RATIOS[code]
                    if ratio is None:
                        ref *= F(k,16)**n
                    else:
                        ref *= (F(256-k+k*ratio,240+16*ratio))**n
                self.assertEqual(ref,F(raw[k],raw[16]))

    def test_omit(self):
        rng = np.random.default_rng(65)
        prefix = rng.integers(0,5,size=(m.P,m.B))
        a,_,weights = p.policies(prefix)
        for key,w in a.items():
            self.assertTrue(((w>=0)&(w<=m.WEIGHT)).all())
            self.assertTrue((w.sum(axis=1)==m.WEIGHT).all())
        self.assertTrue((a["main"][:,m.ANCHOR]>=m.HALF).all())
        altered = prefix.copy()
        altered[19] = 0
        _,_,other = p.policies(altered)
        self.assertTrue(np.array_equal(other[19],weights[19]))
        self.assertFalse(np.array_equal(other,weights))

    def test_permutation(self):
        rng = np.random.default_rng(17)
        prefix = rng.choice(5,size=(m.P,m.B),p=[.5,.25,.125,.0625,.0625])
        order = rng.permutation(m.P)
        answers,allow,priors = p.policies(prefix)
        permuted,permitted,shuffled = p.policies(prefix[order])
        self.assertEqual([allow[i] for i in order],permitted)
        self.assertTrue(np.array_equal(priors[order],shuffled))
        for key,weights in answers.items():
            self.assertTrue(np.array_equal(weights[order],permuted[key]))
        for j,flag in enumerate(allow):
            if not flag:
                self.assertEqual(answers["main"][j,m.ANCHOR],m.WEIGHT)
                self.assertTrue(np.array_equal(answers["local"][j],answers["known"][j]))

    def test_prior(self):
        self.assertEqual(sum(p.BASE),576)
        self.assertEqual(p.apportion((1,1,1),5),(2,2,1))
        self.assertEqual(p.ASSIGN[14],m.x.RATES.index(240))
        self.assertRaises(ArithmeticError,p.relative,(0,0,0,0,0))
        self.assertRaises(ArithmeticError,p.apportion,(0,0,0),2)
