from fractions import Fraction as F
from itertools import product
import json
import unittest

from .changes1238 import HERE, S, reconcile, reward, ticket_max, tiny, value


class Checks(unittest.TestCase):
    def test_exhaustive(self):
        for d in (1,2,3):
            for lo,hi in ((50,100),(55,70),(57,76),(60,100),(52,58)):
                endpoints = (F(lo,100),F(hi,100))
                n,lower,upper = ticket_max(*endpoints,d)
                table = [[value(p,F(k,2*d),False) for k in range(2*d+1)] for p in endpoints]
                best,winner = max((min(sum(row[k] for k in a)/4 for row in table),a)
                                  for a in product(range(2*d+1),repeat=4))
                self.assertEqual((n,lower),(sum(winner),best))
                self.assertTrue(lower<=upper<=lower+F(1,10**40))

    def test_allocation(self):
        case = json.loads((HERE/"changes1238.json").read_bytes())["tickets"][0]
        row = dict(reliability_percent=case["percent"],balanced_total=case["optimal_count"],
                   balanced_value=[case["score_floor"],case["score_ceil"]],
                   balanced_law=[[215086494,[1]*4],[1,[1,1,0,0]],[4079880801,[0]*4]])
        self.assertEqual(reconcile(row),case)
        row["balanced_law"][1][1] = [2,0,0,0]
        with self.assertRaises(ValueError):
            reconcile(row)

    def test_pinned(self):
        observed = json.loads((HERE/"observed1238.json").read_bytes())
        self.assertEqual(tiny(observed,observed)["positions"],762)
        with self.assertRaises(ValueError):
            tiny(observed,{**observed,"parameters":260031})

    def test_reward(self):
        for m in range(161):
            self.assertTrue(0<=reward(m,False)<=reward(m,True)<F(1,4))
            self.assertLess(reward(m,True)-reward(m,False),F(1,S*S))
