import unittest
from itertools import product
from .open_cost import smaller,overlap,compare


class Cost(unittest.TestCase):
    def test_integer_ranges(self):
        for a,b in product(range(-10,11),range(-8,9)):
            iv = smaller(a,b)
            for n in range(1,24):
                self.assertEqual(bool(iv) and n>=iv[0] and (iv[1] is None or n<=iv[1]),a+b*n<0)

    def test_exact_bounds(self):
        for n in range(1,6):
            vals = {}
            for x,y in product(product([0,1],repeat=n),repeat=2):
                vals.setdefault((sum(x),sum(y)),set()).add(sum(a*b for a,b in zip(x,y)))
            for (x,y),s in vals.items():
                r = overlap({0:[n,x]},{0:[n,y]})
                self.assertEqual(r,[min(s),max(s)])
        self.assertRaises(ValueError,overlap,{0:[1,1]},{0:[2,1]})

    def test_reversal(self):
        a = dict(groups={1:[5,1]},upfront=3,replay=7,solved=1)
        b = dict(groups={1:[5,3]},upfront=10,replay=5,solved=3)
        self.assertEqual(compare(a,b),dict(lower_cost=[1,3],lower_per_success=[],gained=[0,1],lost=[2,3]))
