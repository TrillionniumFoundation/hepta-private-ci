from collections import Counter
from fractions import Fraction as F
from itertools import product
import json
from math import comb
import unittest
from .excursions import visits,split,error_mass,MASS,run
from .twenty import HERE


class Walk(unittest.TestCase):
    def test_bruteforce(self):
        for n in range(1,10):
            by_count=Counter()
            weights=Counter()
            for steps in product((-1,1),repeat=n):
                w=steps.count(-1)
                if w*2>=n:
                    continue
                y=0
                starts=[]
                mistakes=0
                for x in steps:
                    if not y:
                        starts.append(x)
                    else:
                        mistakes+=int(x*y<0)
                    y+=x
                by_count[w,len(starts)]+=1
                self.assertEqual(mistakes,w)
                for coins in product((-1,1),repeat=len(starts)):
                    shifts=sum(x!=z for x,z in zip(starts,coins))
                    weights[w,shifts]+=F(1,2**len(starts))
            for w in range((n+1)//2):
                self.assertEqual(dict(visits(n,w,n)),
                                 {j:a for (u,j),a in by_count.items() if u==w})
                vals,count=split(n,w,n)
                self.assertEqual(sum(vals),count)
                for i,v in enumerate(vals):
                    self.assertEqual(F(v,count),weights[w,i]/comb(n,w))

    def test_record(self):
        doc=json.loads((HERE/"excursions.json").read_bytes())
        self.assertEqual(run(),doc)
        self.assertLess(MASS-sum(error_mass()),MASS//10**20)
        for key,r in doc["rows"].items():
            self.assertLessEqual(r["any_low"],r["any_high"])
            self.assertEqual(r["any_high"]<=doc["unit"]//20,key=="7/8")
            self.assertEqual(r["any_low"]>doc["unit"]//20,key!="7/8")
