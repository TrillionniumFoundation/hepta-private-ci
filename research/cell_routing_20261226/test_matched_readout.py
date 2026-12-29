from copy import deepcopy
import json
from unittest import TestCase

from matched_readout_check import ROOT,summary


class Matched(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads((ROOT/"matched_readout.json").read_bytes())

    def test_summary(self):
        s = summary(self.rows)
        self.assertEqual(json.loads(json.dumps(s)),json.loads((ROOT/"matched_summary.json").read_bytes()))
        self.assertEqual(sum(v["pairs"] for v in s["clocks"].values()),54)
        self.assertEqual(len(s["groups"]),18)

    def test_unmatched_clock(self):
        data = deepcopy(self.rows)
        data["runs"][1]["fit"]["ns"]["reverse"][0][1] += 1
        with self.assertRaises(ValueError):
            summary(data)

    def test_missing_mask(self):
        data = deepcopy(self.rows)
        data["runs"][0]["dev"]["shared"]["mse"]["edit"].pop()
        with self.assertRaises(ValueError):
            summary(data)

    def test_bad_withdrawal(self):
        data = deepcopy(self.rows)
        data["runs"][-1]["fit"]["qr"]["removed"]["rows"] += 1
        with self.assertRaises(ValueError):
            summary(data)

    def test_incorrect_scenario(self):
        data = deepcopy(self.rows)
        d = data["meta"][2]["scenarios"]
        d["alarm"] = d.pop("calendar")
        with self.assertRaises(ValueError):
            summary(data)
