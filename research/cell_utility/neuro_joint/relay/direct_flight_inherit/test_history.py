from fractions import Fraction as F
from itertools import product,permutations
from unittest import TestCase
from .history import (METHODS,initial,buy,update,distribution,summarize,sequence,transfer,
                      HALF,align,upper)
from .replay import repeated


class Methods(TestCase):
    def test_orders(self):
        y = (12,15,15,12)
        for method in METHODS:
            row = distribution(y,method)
            for law in ("iid","persistent","mixed"):
                results = [distribution(values,method)[law]["net"][0] for values in permutations(y)]
                net = row[law]["net"]
                self.assertEqual([sum(results)/len(results),min(results),max(results)],net[2:])

    def test_brier(self):
        y = (12,15,12,15)
        for mode in ("edit","bp","fixed","cold","reset","reset_bp"):
            totals = [F(0)]*4
            for flags in product((0,1),repeat=2*len(y)):
                s = initial(mode)
                w = F(1,2**len(flags))
                for i,amount in enumerate(y):
                    if not flags[2*i]:
                        continue
                    z = flags[2*i+1]
                    error = (z-s[2])**2
                    totals[2] += w*error
                    if buy(mode,s):
                        totals[0] += w
                        totals[1] += w*error
                        totals[3] += w*(z*amount-11)
                        s = update(mode,s,z)
            check = summarize(y,mode,"iid")
            self.assertEqual(totals,[*check["stats"],check["net"][0]])

    def test_equivalence(self):
        for flags in product((0,1),repeat=8):
            for pair in (("edit","bp"),("reset","reset_bp")):
                a,b = map(initial,pair)
                for bit in flags:
                    self.assertEqual(a,b)
                    if not buy(pair[0],a):
                        break
                    a = update(pair[0],a,bit)
                    b = update(pair[1],b,bit)
                    self.assertEqual(a,b)
        self.assertNotEqual(update("edit",initial("edit"),1),update("fixed",initial("fixed"),1))

    def test_hidden_slots(self):
        amount = F(14)
        self.assertEqual(upper(1,0,amount),0)
        self.assertEqual(upper(1,1,amount),F(1,3))
        self.assertGreater(upper(4,0,amount),0)
        for k in range(1,9):
            n = summarize((14,)*k,"latch","iid")
            self.assertEqual(n["stats"][0],2*(1-F(3,4)**k))
            self.assertEqual(n["net"][0],-4*n["stats"][0])
            money,count,distinct = repeated((14,),"latch",False)[k if k in (1,2,4,8) else 1]
            self.assertEqual(distinct,HALF)

    def test_turnover(self):
        self.assertEqual(transfer("latch",6,16),[2,1,1,30,270,4])
        self.assertEqual(transfer("reset",6,16),[1,0,0,0,0,2])
        self.assertEqual(transfer("stop",0,16),[1,0,0,0,0,2])
