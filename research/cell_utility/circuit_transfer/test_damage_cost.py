import unittest
from fractions import Fraction as Q
import damage_cost as d


class Damage(unittest.TestCase):
    def test_parallel_lines(self):
        self.assertEqual(d.regions({"a":(1,1),"b":(2,1),"c":(2,1)}),
                         {"b":["1",None],"c":["1",None]})

    def test_prices(self):
        for table in d.result()["panels"].values():
            x = table["values"]
            edges = table["all"]
            for price in [Q(i,10) for i in range(10,101)]+[Q(47,31),Q(69,22)]:
                value = {k:a-b*price for k,(a,b) in x.items()}
                expected = {k for k,v in value.items() if v==max(value.values())}
                observed = {k for k,(l,h) in edges.items() if Q(l)<=price and (h is None or price<=Q(h))}
                self.assertEqual(observed,expected)
