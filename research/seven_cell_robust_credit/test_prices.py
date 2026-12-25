"""Compare all batch schedules on small instances, independent of DP."""
from itertools import product
import random
import unittest

from batch_price import plan,metrics,schedule


def exact(i,j,n,p,t):
    return t+n*(p+4*(j-i))


def brute(width,prefixes,tax):
    rows=[]
    for include in product((False,True),repeat=width-1):
        cuts=[k+1 for k,v in enumerate(include) if v]+[width]
        visits=score=0
        for stop in prefixes:
            if stop==0:
                continue
            delivered=0
            for cut in cuts:
                visits+=1
                score+=tax+4*(cut-delivered)
                delivered=cut
                if cut>=stop:
                    break
        rows.append((score,visits,tuple(-v for v in cuts),cuts))
    return min(rows)


class PriceTests(unittest.TestCase):
    def test_all_subdivisions(self):
        rng=random.Random(13206)
        for d in range(1,10):
            for i in range(16):
                orders=[rng.randrange(d+1) for j in range(3*i)]
                for tax in (0,1,4,16,64):
                    expected=brute(d,orders,tax)
                    observed=plan(d,orders,tax,exact)
                    self.assertEqual(observed,expected[-1])
                    self.assertEqual(metrics(d,observed,orders,tax)[:2],expected[:2])

    def test_zero_support_and_width_preference(self):
        self.assertEqual(plan(30,[0]*5,1,exact),[30])
        self.assertEqual(plan(8,[0,2,2,5,8],0,exact),[2,5,8])

    def test_same_price(self):
        orders=[1,3,27,27,28,30,30]
        for tax in (0,4,16,64):
            tables=schedule(30,orders,tax,exact)
            charge=lambda name:metrics(30,tables[name],orders,tax)[:2]
            for name in tables:
                self.assertLessEqual(charge("dynamic"),charge(name))

    def test_no_decreasing_or_uncovered(self):
        for stops in ([4,2,7],[0,7],[7,7],[1,5],[]):
            with self.assertRaises(ValueError):
                metrics(7,stops,[2,7],4)


if __name__=="__main__":
    unittest.main()
