from fractions import Fraction as F
import unittest

from . import solve as s

p=s.p


class Menus(unittest.TestCase):
    def test_pareto(self):
        group={"a":(4,3,0,2),"b":(3,3,0,1),"c":(4,3,0,2),"d":(2,4,0,1)}
        self.assertEqual(set(p.frontier(group)),{"a","d"})

    def test_equal_gates(self):
        base={tag:{"by_class":[[1]*8]*4} for tag in s.KEYS}
        rows=s.all_gates([dict(records=base)]*4)
        for cap in (1,2,4):
            audit=s.evaluate(rows,(4,)*4,cap)
            for item in audit["results"].values():
                self.assertEqual(item["advantage"]["upper"],"0")
                self.assertTrue(item["negative_regret"]["exact"])

    def test_unequal(self):
        data={k+"-0000":(int(k=="012"),)*4 for k in s.KEYS}
        success=p.checked(data,(1,)*4,"balanced",[F(0)]*4)
        self.assertEqual(success["lower"],"1/3")
        self.assertEqual(success["upper"],"1/3")
        success["multipliers"][0]="-3"
        sets={k:{k+"-0000":data[k+"-0000"]} for k in s.KEYS}
        with self.assertRaises(AssertionError):
            p.validate_full(sets,(1,)*4,"balanced",success)
