import unittest
from collections import Counter
from fractions import Fraction as F
from itertools import combinations,product,permutations
from math import comb
from .law import slots,WIDTH,ORDERS,upper,state_bound
from .transport import exchange


class Test(unittest.TestCase):
    def test_count_bound(self):
        for N,m,n in ((3,2,2),(4,2,2),(4,2,3),(5,2,4)):
            a = list(combinations(range(N),m))
            b = list(combinations(range(N),n))
            def all_counts(rows):
                for values in product(*rows):
                    yield Counter(values)
            if N<=4:
                best = max(sum(x[k]*y[k] for k in range(N)) for x in all_counts(a) for y in all_counts(b))
                self.assertEqual(best,sum(comb(i,m-1)*comb(i,n-1) for i in range(N)))
            pairs = [(u,v) for u in a for v in b if len(set(u)&set(v))==1]
            self.assertEqual(len(pairs),N*comb(N-1,m-1)*comb(N-m,n-1))
            for u,v in pairs:
                choices = [(min(u,key=t.index),min(v,key=t.index)) for t in permutations(range(N))]
                p = F(sum(x==y for x,y in choices),len(choices))
                self.assertEqual(p,F(1,m+n-1))
                self.assertLessEqual(p,upper(N,m,n))
        self.assertEqual(upper(16,1,4),F(1,4))
        self.assertGreaterEqual(upper(4096,2,4),F(1,5))
        self.assertLess(upper(4096,2,4),F(201,1000))

    def test_positive_limit(self):
        self.assertEqual(state_bound(2),2)
        d = 4
        sets = [set(x) for x in combinations(range(d),d//2) if 0 in x]
        self.assertEqual(len(sets),3)
        nodes = list(product((0,1),repeat=len(sets)))
        self.assertEqual(len(nodes),state_bound(d))
        def wins(x,y):
            j = next(i for i,(a,b) in enumerate(zip(x,y)) if a!=b)
            return sets[j] if x[j] else set(range(d))-sets[j]
        for x,y,z in permutations(nodes,3):
            self.assertTrue(wins(x,y)&wins(x,z))
            self.assertFalse(wins(x,y)&wins(y,x))

    def test_uniform(self):
        day = "2000-01-01"
        a,b,c,d = [(x,day) for x in ("a","b","c","d")]
        for order in ORDERS:
            for n in range(1,5):
                for row in permutations((a,b,c,d),n):
                    self.assertEqual(Counter(slots(row,order)),{x:WIDTH//n for x in row})
        self.assertTrue(all(x!=y for x,y in zip(slots((a,b),"source"),slots((b,c),"source"))))

    def test_frames(self):
        day = "2000-01-01"
        a,b,c,d = [(x,day) for x in ("a","bb","c","d")]
        rows = {0:(a,b),1:(a,c),2:(d,b,c)}
        owners = {0:0,1:1,2:1}
        for order in ORDERS:
            counters = Counter()
            for shared in (False,True):
                for seed in range(6):
                    out,laws,s = exchange(rows,owners,order,shared,seed,7,lambda x:0 if x==a else 1)
                    self.assertTrue(all(x in rows[i] and z==int(x!=a) for i,(x,z) in out.items()))
                    self.assertEqual(s["seed"],35*int(shared))
                    self.assertEqual(s["ack"],28*int(shared))
                    self.assertEqual(s["packets"],28*int(shared))
                    self.assertEqual(len(laws),1 if shared else 2)
                    counters[shared] = s["expected_calls"]
                self.assertEqual(exchange({},{},order,shared,3,7,lambda x:1)[2]["bytes"],133*int(shared))
            self.assertLessEqual(counters[True],counters[False])
