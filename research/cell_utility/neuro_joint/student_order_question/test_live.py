from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

import numpy as np

from . import bound as b, live


class Questions(unittest.TestCase):
    def test_charge_after_refusal(self):
        template = np.zeros(len(live.FIELDS), np.int64)
        template[live.RIGHT] = live.p.SCALE
        wrong = template.copy()
        wrong[live.RIGHT], wrong[live.MISTAKEN] = 0, live.p.SCALE
        bank = [dict(public3=template, safe3=template), dict(public3=wrong, safe3=wrong)]
        out = live.ask(bank, 0, 3, "persistent", True)
        self.assertEqual(F(int(out[live.RESERVED]), live.SCALE), 3)
        self.assertEqual(F(int(out[live.QUERIES]), live.SCALE), F(14,5))
        self.assertEqual(F(int(out[live.MISTAKEN]), live.SCALE), F(1,20))

    def test_stops_and_cost(self):
        report = json.loads((b.HERE/"results.json").read_bytes())
        self.assertTrue(report["pristine"])
        self.assertEqual(report["reads"], 2048)
        for k,v in report["sources"].items():
            self.assertEqual(sha256((b.HERE/k).read_bytes()).hexdigest(), v)
        for key, row in report["results"].items():
            self.assertEqual(row["fixed"], float(F(row["exact"])))
            self.assertAlmostEqual(row["actual"] - row["fixed"],
                                   .1*(row["reserved"]-row["order_queries"]))
            self.assertEqual(row["unauthorized"], 0)
            self.assertLessEqual(row["wrong_order_write"], row["wrong_proposal"])
            self.assertAlmostEqual(row["write"]+row["declined_confirmation"], row["confirmations"])
            if "/" in key:
                self.assertAlmostEqual(row["mistaken"] + row["right"] + row["denied"] + row["conflict"], 1)
                if "reduced" in key:
                    self.assertLessEqual(F(row["worst_observed"]), b.s.LIMIT)
