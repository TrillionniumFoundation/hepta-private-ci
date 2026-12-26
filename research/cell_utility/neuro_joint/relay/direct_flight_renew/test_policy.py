from fractions import Fraction as F
from functools import lru_cache
from math import isqrt
from itertools import product
from unittest import TestCase
from .policy import RULES,PERIODS,initial,wait,eligible,metric,advance,lower,charges


class Policies(TestCase):
    def test_deadline(self):
        for d in PERIODS:
            self.assertEqual(charges(d),2)
            s = eligible(d,0,0)
            for _ in range(d-1):
                self.assertGreater(wait(d,s),0)
                s = eligible(d,s,None)
            self.assertEqual(wait(d,s),0)
            self.assertEqual(eligible(d,s,1),0)
        for rule in ("latch","edit"):
            s = eligible(rule,initial(rule),0)
            for _ in range(128):
                self.assertEqual(wait(rule,s),-1)
                s = eligible(rule,s,None)
            with self.assertRaises(ValueError):
                eligible(rule,s,1)

    def test_exact_switch(self):
        y = (12,15,15,12)
        for rule,start,cut in product(RULES,(False,True),range(len(y)+1)):
            expected,info = metric(y,rule,cut,start)
            accum = [0]*5
            hits = skips = lag = eligible_lag = 0
            for bits in product(range(4),repeat=len(y)):
                state = initial(rule)
                first = after = 0
                for i,(v,b) in enumerate(zip(y,bits,strict=True)):
                    persistent = start if i<cut else not start
                    gate,z = divmod(b,2)
                    if not gate:
                        continue
                    if persistent:
                        accum[4] += v-11
                        z = 1
                    if i>=cut:
                        after += 1
                    if wait(rule,state):
                        state = eligible(rule,state,None)
                        accum[2] += persistent
                        continue
                    accum[0] += 1
                    accum[1] += v*z-11
                    if not start and i>=cut and not first:
                        first = i-cut+1
                        lag += first
                        eligible_lag += after
                    state = eligible(rule,state,z)
                skips += int(not after)
                hits += int(bool(first))
            accum[3] = accum[4]-accum[1]
            normal = 4**len(y)
            self.assertEqual(expected,tuple(F(v,normal) for v in accum))
            if not start:
                rec = advance(info,tuple(range(cut,len(y))),cut)
                self.assertEqual(rec[0],F(hits,normal))
                self.assertEqual(rec[1],F(skips,normal))
                self.assertEqual(rec[3],F(lag,hits) if hits else None)
                self.assertEqual(rec[5],F(eligible_lag,hits) if hits else None)

    def test_minimum_probes(self):
        @lru_cache(None)
        def solve(n,d,w,obligation):
            if not n:
                return F(0)
            success = solve(n-1,d,0 if obligation else d-1,obligation)
            failure = solve(n-1,d,d-1,obligation)
            take = 1+(success+failure)/2
            return min(take,solve(n-1,d,w-1,obligation)) if w else take
        for n,d in product(range(25),range(1,10)):
            self.assertEqual(solve(n,d,d-1,False),n//d)
            after = {0: F(1)}
            count = 0
            for _ in range(n):
                updated = {}
                for w,mass in after.items():
                    if w:
                        updated[w-1] = updated.get(w-1,0)+mass
                    else:
                        count += mass
                        for j in (0,d-1):
                            updated[j] = updated.get(j,0)+mass/2
                after = updated
            self.assertEqual(solve(n,d,0,True),count)
            self.assertTrue(F(2*n,d+1)<=count<F(2*n,d+1)+2)

    def test_bound(self):
        for k in range(1,35):
            amount,b,l = lower(k)
            self.assertTrue(b*l<=k)
            self.assertEqual(amount,F(7*b*l,14*b+4*l))
            self.assertGreaterEqual(amount,F(isqrt(k),4))
