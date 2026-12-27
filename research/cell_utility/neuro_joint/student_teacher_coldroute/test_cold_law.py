from itertools import permutations
from collections import Counter
from math import factorial
from fractions import Fraction
from unittest import TestCase
from .cold_law import stopped,analyze


class Stopping(TestCase):
    def test_all_orders(self):
        families=[(24,24,24),(40,40,38),(4,7,9),(22,21,15),(2,4,5),(90,90,1)]
        observed=Counter()
        for order in permutations(families):
            x=y=z=0
            for k,(a,b,c) in enumerate(order):
                x+=a
                y+=b
                z+=c
                if min(x,y,z)>=24:
                    observed[k+1,x+y+z>117]+=1
                    break
        result=stopped(families)
        self.assertEqual(result,{k:Fraction(v,factorial(6)) for k,v in observed.items()})
        self.assertEqual(analyze(families,"short",1)["left"],"1/3")
        self.assertEqual(analyze(families,"long",1)["left"],"2/3")
        self.assertEqual(Fraction(analyze(families,"count",117)["left"]),
                         sum(v for (k,over),v in result.items() if over))

    def test_minimal(self):
        self.assertEqual(analyze([(39,39,39)],"count",117)["left"],"0")
        self.assertEqual(analyze([(39,39,40)],"count",117)["left"],"1")
        self.assertEqual(analyze([(0,0,0),(24,24,24)],"long",1)["expected_cold"],"3/2")
