from fractions import Fraction as F
from itertools import product
from math import prod
from pathlib import Path
import json
import unittest

import terminal_pairs as t


class Terminal(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((t.HOME/"terminal_projection.json").read_bytes())

    def test_reconcile(self):
        result = t.audit(self.data)
        self.assertEqual(result,json.loads((t.HOME/"terminal_pairs.json").read_bytes()))
        self.assertEqual((result["actors"],result["endpoints"],result["passed_coordinates"]),(126264,46748,8))
        for table in result["pairs"].values():
            self.assertEqual(table["ball_adam-ball_direct"]["win_floor"],111)
            for a in self.data["passes"]:
                self.assertTrue(table[a+"-e6"]["product_at_least_10000"])
                for b in self.data["passes"]:
                    if a!=b:
                        self.assertTrue(table[a+"-"+b]["ceiling_below_nine"])

    def test_small_exact_pairs(self):
        def summarize(v):
            return t.masses(len(v),F(sum(v),len(v)),
                            dict(positive=sum(x>0 for x in v),negative=sum(x<0 for x in v),zero=v.count(0)))
        # In each world both policies can only keep or invert the same binary choice.
        options = {(0,0)}
        for x in (-2,-1,1,2):
            options.update(((x,0),(0,x),(x,x)))
        for pairs in product(sorted(options),repeat=3):
            a,b = zip(*pairs)
            diff = [x-y for x,y in pairs]
            z = t.compare(3,summarize(a),summarize(b))
            self.assertEqual(F(z["delta"]),F(sum(diff),3))
            self.assertGreaterEqual(F(z["max_absolute_sum"]),sum(map(abs,diff)))
            self.assertGreaterEqual(sum(x>0 for x in diff),z["win_floor"])
            self.assertGreaterEqual(sum(x<0 for x in diff),z["loss_floor"])
            bound = F(3,2)**z["positive_power"]*F(1,2)**z["negative_power"]
            self.assertLessEqual(bound,prod(1+F(x,4) for x in diff))

    def test_reject_wrong_mix(self):
        self.data["coordinates"][1]["component_lower"][0] = "0"
        with self.assertRaises(ValueError):
            t.audit(self.data)

    def test_reject_wrong_tail(self):
        self.data["tail"]["learned"]["ball_direct"] = "3/10"
        with self.assertRaises(ValueError):
            t.audit(self.data)

    def test_reject_wrong_count(self):
        self.data["quality"][1]["sign_counts"]["learned"]["positive"] += 1
        with self.assertRaises(ValueError):
            t.audit(self.data)


if __name__=="__main__":
    unittest.main()
