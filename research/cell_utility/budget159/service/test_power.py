from fractions import Fraction as F
from math import comb
import json
import unittest
from .dual import HERE,run
from .power import tails,verify


class Samples(unittest.TestCase):
    def test_small_exact(self):
        for n in (1,2,5,11,17,32):
            for p in (F(1,3),F(1,2),F(17,18),F(1,32)):
                mass=[comb(n,j)*p**j*(1-p)**(n-j) for j in range(n+1)]
                for j in range(n+1):
                    (a,b),(c,d)=tails(n,p,j)
                    self.assertTrue(a<=sum(mass[j+1:])<=b)
                    self.assertTrue(c<=mass[j]<=d)
                    self.assertLess(max(b-a,d-c),F(1,10**35))

    def test_records(self):
        p=json.loads((HERE/"power.json").read_bytes())
        self.assertTrue(verify(p))
        p["rows"][1]["known"]["at"]["threshold"]+=1
        with self.assertRaises(ValueError):
            verify(p)
        for tpl in ((-1,F(1,3),1),(8,F(1,2),9),(8,F(1),7)):
            with self.assertRaises(ValueError):
                tails(*tpl)

    def test_independent_minimum(self):
        d=json.loads((HERE/"dual.json").read_bytes())
        self.assertEqual(run(),d)
        for row in d["rows"]:
            self.assertLess(row["shared"]["n"],row["split"]["n"])
            for a in ("shared","split"):
                self.assertLess(row[a]["earlier_upper"],950000000000000000)
                self.assertGreaterEqual(row[a]["attained_lower"],950000000000000000)
