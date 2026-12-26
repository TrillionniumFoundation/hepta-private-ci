"""Check the published totals offline, without any SDK, worker or trajectory."""
import json
from pathlib import Path
import unittest

from .audit import ROUTES, saved, summarize


class Totals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.current, cls.prior = saved()
        cls.replay = json.loads(Path(__file__).with_name("audit.json").read_text())

    def test_recompute(self):
        out = summarize(self.current, self.prior, self.replay["geometry"])
        for key, value in out.items():
            self.assertEqual(value, self.replay[key])
        self.assertEqual(self.replay["geometry"], dict(trials=495, windows=2770, steps=5800,
                                                        proof=1254, loss_proof=14, max_steps=29))
        self.assertEqual(sum(x["sent"]+x["received"] for t in self.current["traffic"].values()
                             for x in t.values()), self.replay["measured_B"])

    def test_coverage(self):
        self.assertEqual(self.replay["states"]["Fc"], {"0": 495})
        self.assertEqual(self.replay["states"]["Xs"], self.replay["states"]["Xc"])
        self.assertEqual(set(self.replay["states"]["Xc"]), set("0123"))
        for k in ROUTES:
            raw = self.current["traffic"][k]
            self.assertEqual(raw["first"]["n"], 495)
            self.assertEqual(raw["conflict"]["n"], 6)
            self.assertEqual(raw["prepare"]["n"], 5800)
            self.assertEqual(raw["lost_retry"]["n"], 6)
            self.assertEqual(raw["repeat"]["n"], 489)
            self.assertEqual(raw["denied"]["n"], 6)

    def test_losses_and_controls(self):
        costs = self.replay["prices"]
        self.assertEqual(costs["D"]["hot"], costs["P"]["hot"])
        self.assertEqual(costs["Fs"]["minimal"], costs["Fc"]["minimal"])
        self.assertEqual(costs["Fs"]["full"]-costs["Fc"]["full"], 495)
        gains = self.replay["saved_over_D"]
        self.assertEqual(gains["Fs"]["hot"], 36-495)
        self.assertEqual(gains["Fc"]["hot"], 36)
        self.assertEqual(gains["Fc"]["live"], 36)
        self.assertEqual(gains["Fc"]["hot_minimal"], 36-495)
        self.assertEqual(gains["Fc"]["hot_full"], 2*36)
        self.assertLess(costs["D"]["cold_full"], costs["Fc"]["cold_full"])
