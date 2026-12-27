"""The public E6 study contains no weights. These tests exercise margins and saved evidence."""
from fractions import Fraction as F
from pathlib import Path
import json
import unittest

from e6_prices import SCALE,interval,joint,root


class Prices(unittest.TestCase):
    def test_crossing(self):
        self.assertEqual(root([F(-1),F(-1)],[0,0],[F(2),F(2)]),[SCALE//2]*2)
        self.assertEqual(root([F(-3),F(-1)],[0,1],[F(1),F(3)]),[0,3*SCALE])
        self.assertEqual(root([F(1),F(3)],[0,1],[F(1),F(3)]),[-4*SCALE,-(SCALE//3)])
        self.assertEqual(interval(F(-1,3),F(1,3)),[-(SCALE//3)-1,SCALE//3+1])
        with self.assertRaises(ValueError):
            root([F(-1),F(-1)],[0,0],[F(0),F(1)])

    def test_strict_gate(self):
        u = dict(mean=0,calls=0,risk=0,J=1)
        self.assertTrue(joint(u))
        self.assertFalse(joint(dict(u,J=0)))
        self.assertFalse(joint(dict(u,mean=-1)))

    def test_report(self):
        report = json.loads(Path(__file__).with_name("e6_prices.json").read_bytes())
        rows = report["comparisons"]
        self.assertEqual(len(rows),18)
        self.assertEqual(len([v for v in rows.values() if v["empirical"]]),2)
        self.assertFalse(any(v["finite"] for v in rows.values()))
        self.assertEqual(sum(k.endswith("/e6") and v["delta"]["mean"][1]<0
                             for k,v in rows.items()),12)
        self.assertIsNone(report["cost"]["process_ratio"])
        self.assertTrue(.98<report["cost"]["projection_share"]<1)
