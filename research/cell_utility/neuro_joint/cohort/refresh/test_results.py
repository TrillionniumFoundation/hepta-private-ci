"""Audit frozen and current graph contrasts using aggregate results only."""
import json
import unittest

from .fit import HERE, program


class TestRefreshResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((HERE/"results.json").read_text())
        cls.lock = json.loads((HERE/"training.json").read_text())

    def test_binding_and_groups(self):
        self.assertEqual(self.lock["program"], program())
        self.assertEqual(self.lock["weights"], self.report["weights"])
        original = json.loads((HERE.parent/"results.json").read_text())
        self.assertEqual(self.report["dialogues"], original["dialogues"])
        self.assertEqual(self.report["steps"], original["steps"])
        for case in self.lock["stability"].values():
            self.assertAlmostEqual(case["address"]["mean"] + case["same_service_replacement"]["mean"]
                                   + case["changed_service"]["mean"], 1.)

    def test_signs_and_pairing(self):
        scores = self.report["metrics"]
        for frozen, rows in self.report["contrasts"].items():
            for k, row in rows.items():
                diff = scores[k]["brier"] - scores[frozen]["brier"]
                self.assertAlmostEqual(row["gain"], diff)
                self.assertAlmostEqual(sum(row["by_source"])/26, diff)
                self.assertAlmostEqual((row["forward"] + row["reverse"])/2, diff)
                self.assertEqual(row["wins"], sum(x > 0 for x in row["by_source"]))
                ok = diff >= .001 and row["wins"] >= 14 and min(row["forward"], row["reverse"],
                                                                  row["interval_95"][0]) > 0
                self.assertEqual(row["passed"], ok)
            self.assertEqual(rows["random"]["passed"], self.report["gates"][frozen])

    def test_assignment(self):
        swap = self.report["within_service"]
        self.assertAlmostEqual(self.report["metrics"]["frozen_joint"]["direction_brier"][0], swap["observed"])
        self.assertAlmostEqual(swap["gain"] + swap["observed"], swap["expected"])
        self.assertEqual(swap["alternatives"], 16*32*26 - 10*swap["same_pairs"])
        self.assertEqual(swap["draws"], 9999)
        self.assertTrue(1/10000 <= swap["p"] <= 1)
        self.assertEqual(self.report["gates"]["address_value"], swap["gain"] >= .001 and swap["p"] <= .05)
