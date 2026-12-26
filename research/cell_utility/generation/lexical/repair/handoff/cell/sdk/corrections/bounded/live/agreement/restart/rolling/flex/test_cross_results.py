import json
from pathlib import Path
import unittest

from .cross_costs import account
from .summary import summary


class CrossPanel(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((Path(__file__).parent/"cross.json").read_text())
        self.report = summary(self.data)
        self.check = account(self.data)

    def test_paid_first(self):
        self.assertEqual(self.report["requests_saved"],59)
        self.assertEqual(self.report["search_bytes_saved"],6195)
        self.assertEqual(self.report["both_readers"],dict(net=3928,break_even=1))
        self.assertEqual(self.report["full_training"],dict(net=-211448,break_even=36))
        self.assertEqual(self.check["fees"]["reader"],2267)
        self.assertEqual(self.check["prices"]["fixed"]["reader"]["minimum_price"],39)
        self.assertEqual(self.check["prices"]["fixed"]["reader"]["short_net"],-1972)
        self.assertEqual(self.check["prices"]["oracle_fixed"]["reader"]["net"],1933)
        self.assertEqual(self.check["prices"]["hand"]["reader"]["net"],-2267)
        self.assertEqual(self.check["json_total"],2166)

    def test_effects(self):
        values = self.report["stats"]
        for rule,calls,early in (("student",2199,229),("fixed",2258,170),("hand",2199,229),
                                 ("oracle_fixed",2239,189),("withdrawal",2282,146),
                                 ("swapped",2322,106)):
            row = values[rule]
            self.assertEqual((row["requests"],row["early"],row["found"],row["no_match"]),
                             (calls,early,236,604))
        self.assertEqual(self.check["paired"]["fixed_better"],65)
        self.assertEqual(self.check["paired"]["fixed_worse"],6)
        self.assertEqual(self.check["paired"]["fixed_changed"],401)
        self.assertEqual([g["fixed"] for g in self.report["folds"]],["DD","SS"])
        self.assertEqual([g["learned"] for g in self.report["folds"]],["DS","DS"])

    def test_review(self):
        review = self.check["sensitivity"]
        self.assertEqual([v["table_advantage"] for v in review["by_source"]],[16,24])
        self.assertAlmostEqual(review["expected_saved"],44.41373968931,8)
        self.data["folds"][0]["service"]["results"]["student"]["tasks"]["early"] += 1
        with self.assertRaises(ValueError):
            account(self.data)
