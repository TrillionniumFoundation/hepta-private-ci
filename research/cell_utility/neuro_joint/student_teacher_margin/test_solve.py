from unittest import TestCase
from . import solve as s


class Roots(TestCase):
    def test_unknown(self):
        item=s.bracket(lambda q:[q-1,q+2],s.LEVEL)
        self.assertEqual(item["pass_at"],s.LEVEL-2)
        self.assertEqual(item["fail_at"],s.LEVEL+2)
        self.assertEqual(item["open_points"],3)
        pair=s.joint(item,item)
        self.assertEqual(pair["margin_ppm"],["-1/5000","1/5000"])

    def test_independent_limits(self):
        a=s.bracket(lambda q:[q,q],s.LEVEL)
        b=s.bracket(lambda q:[q-3,q+1],s.LEVEL)
        combo=s.joint(a,b)
        self.assertEqual(combo["pass_at"],s.LEVEL-1)
        self.assertEqual(combo["fail_at"],s.LEVEL+1)
        self.assertEqual(combo["unknown"],1)
