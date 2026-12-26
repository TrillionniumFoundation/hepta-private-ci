"""Independent accounting against the actual aggregate and the locked offline table."""
from collections import Counter
from fractions import Fraction as Q
from itertools import combinations
import json
from math import comb
from pathlib import Path
import unittest

from .ties import analyze, count_ties


def read(name):
    return json.loads(Path(__file__).with_name(name+".json").read_text())


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("results")
        cls.lock = read("contract")

    def test_one_full_trial(self):
        data = self.data
        self.assertTrue(data["fresh_draw"])
        drawn, = [x for x in data["bands"] if x["first"] == data["realized_band"]]
        base, paid = data["controls"]["base"], data["controls"]["paid"]
        self.assertEqual((base["reads"], paid["reads"]), (6404, 6316))
        self.assertEqual((base["paid"], paid["paid"], paid["lesson_misses"]), (0, 80, 38))
        full = [base, paid, drawn["fixed"]["live"], drawn["reactive"]["live"]]
        for out in full:
            self.assertEqual(out["segments"], 240)
            self.assertEqual(out["tasks"], 4920)
            self.assertLessEqual(360, out["revoked"])
            self.assertLessEqual(out["revoked"], 408)
            self.assertEqual(out["reads"], 4920+out["misses"]+out["paid"]+out["lesson_misses"])
            self.assertEqual(out["learning"], 720+out["feedback"])

    def test_coverage(self):
        self.assertEqual(self.data["reused_segments"], 160)
        self.assertEqual(self.data["reused_tasks"], 3288)
        segments = 480
        tasks = 9840
        for result, expected in zip(self.data["bands"], self.lock["bands"], strict=True):
            self.assertEqual(result["first"], expected["first"])
            self.assertEqual(result["mass"], expected["mass"])
            complete = result["first"] == self.data["realized_band"]
            for name in ("fixed", "reactive"):
                entry = result[name]
                counts, live, pair = entry["counts"], entry["live"], entry["pair"]
                segments += live["segments"]
                tasks += live["tasks"]
                self.assertEqual(live["segments"], 240 if complete else 80)
                self.assertEqual(live["tasks"], 4920 if complete else 1632)
                self.assertEqual(live["candidates"], 80)
                self.assertEqual(live["wait"]+live["paid"], 80)
                self.assertEqual(live["confirmed"]+live["denied"], live["wait"])
                self.assertEqual(live["confirmed"]+live["paid"], live["feedback"])
                self.assertEqual(live["learning"], 3*live["segments"]+live["feedback"])
                if not complete:
                    self.assertEqual(live["revoked"], live["learning"])
                self.assertEqual(pair["improved"]+pair["worse"]+pair["same"], 80)
                self.assertEqual(pair["tasks"], 1632)
                self.assertEqual(pair["mismatches"], 0)
                self.assertEqual(pair["saved"], 6404-counts["reads"])
                self.assertEqual(pair["vs_paid"], 6316-counts["reads"])
                self.assertEqual(counts["learning"], 720+live["feedback"])
                self.assertEqual(counts["tasks"], 4920)
                self.assertEqual(counts["paid"], live["paid"])
                self.assertEqual(expected[name], dict(wait=live["wait"], paid=live["paid"],
                                                     denied=live["denied"], feedback=live["feedback"],
                                                     saved=pair["saved"]))
        self.assertEqual((segments, tasks), (1760, 36000))

    def test_exact_distribution(self):
        for mode in ("fixed", "reactive"):
            outcomes = []
            for row in self.data["bands"]:
                outcomes.extend([row[mode]["counts"]["reads"]]*row["mass"])
            self.assertEqual(len(outcomes), 630)
            ext = self.data["expected"][mode]
            saved = Q(6404)-Q(sum(outcomes), len(outcomes))
            self.assertEqual(str(saved), ext["saved"])
            self.assertEqual(str(saved), self.lock["expected"][mode])
            self.assertEqual(6404-max(outcomes), ext["low"])
            self.assertEqual(6404-min(outcomes), ext["high"])
            for key, sign in (("better", 1), ("equal", 0), ("worse", -1)):
                n = sum((r < 6316)-(r > 6316) == sign for r in outcomes)
                self.assertEqual(str(Q(n, len(outcomes))), ext[key])

    def test_tie_sensitivity(self):
        expected = read("ties")
        self.assertEqual(analyze(), expected)
        self.assertEqual(expected["mean"], self.data["expected"]["fixed"]["saved"])
        self.assertEqual(sum(x["masks"] for x in expected["probabilities"]), comb(26, 18))
        fractions = [Q(x["better"]) for x in expected["probabilities"]]
        self.assertEqual((min(fractions), max(fractions)), (Q(1, 9), Q(9, 10)))
        for p in expected["probabilities"]:
            self.assertEqual(sum(Q(p[k]) for k in ("better", "equal", "worse")), 1)

    def test_small_dp(self):
        values = [(3, 0), (3, 0), (2, 2), (1, 1), (4, 0)]
        for k in range(len(values)+1):
            target = Counter((sum(r[0] for r in rows), sum(r[1] for r in rows))
                             for rows in combinations(values, k))
            self.assertEqual(count_ties([0, 0], values, k), target)
