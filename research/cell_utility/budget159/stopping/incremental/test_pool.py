from fractions import Fraction as F
from itertools import product
from random import Random
from unittest import TestCase
from .pool import Pool,DEN
from ...dominance.bounds import bounds


class Direct:
    @staticmethod
    def metrics(mass,calls,scale):
        left = F(1,20)
        mean = sum(k*v for k,v in mass.items())
        neg = F()
        for key in sorted(mass):
            amount = min(left,mass[key])
            neg -= 20*amount*key
            left -= amount
        return dict(mean=mean,calls=calls,pooled_CVaR95=neg,J=mean-neg/4-calls/100)


def pmf(values,weights,n=F(3,2)):
    return dict(payoff={v:F(w,sum(weights)) for v,w in zip(values,weights,strict=True) if w},calls=n)


class Match(TestCase):
    def test_boundary(self):
        v = list(map(F,(-1,0,1)))
        pool = Pool(v)
        for a,b,c in product((0,1,2,19,20,DEN*100),repeat=3):
            if a+b+c:
                q = pmf(v,[a,b,c])
                pool.update(0,q)
                self.assertEqual(pool.metrics(),bounds([q],Direct))

    def test_replacements(self):
        rng = Random(1032)
        for m in (1,3,5,20):
            values = [F(k,64) for k in range(-12,8)]
            pool = Pool(values)
            rows = {}
            for _ in range(100):
                i = rng.randrange(m)
                q = pmf(rng.sample(values,5),[rng.randrange(1,100) for _ in range(5)],
                        F(1)+F(rng.randrange(6),7))
                old = rows.get(i)
                before = pool.metrics() if rows else None
                pool.update(i,q)
                rows[i] = q
                self.assertEqual(pool.metrics(),bounds(list(rows.values()),Direct))
                if old is not None:
                    pool.update(i,old)
                    self.assertEqual(pool.metrics(),before)
                    pool.update(i,q)

    def test_domain(self):
        with self.assertRaises(ValueError):
            Pool([F(1,3)])
        pool = Pool([F(0)])
        pool.update(0,pmf([F(0)],[1]))
        z = pool.metrics()
        self.assertEqual(z["pooled_CVaR95"],(F(0),F(0)))
        with self.assertRaises(ValueError):
            pool.update(0,pmf([F(1)],[1]))
        self.assertEqual(pool.metrics(),z)
