"""Independent arithmetic checks over published aggregates only."""
from pathlib import Path
import json
import unittest

from .costs import derive
from .model import ARMS, NTEST, NTRAIN, PRICE, PERMUTATIONS

HERE = Path(__file__).resolve().parent


class Aggregates(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((HERE/"results.json").read_text())
        self.lock = json.loads((HERE/"lock.json").read_text())

    def test_permissions(self):
        d = self.data
        self.assertEqual(sum(d["election"].values()), NTEST)
        self.assertEqual(d["unchanged"], NTEST*len(ARMS))
        self.assertEqual(d["shuffled_bytes"], NTEST*PERMUTATIONS)
        for k in ARMS:
            c = d["operations"][k]
            self.assertEqual(c["tasks"], NTEST)
            self.assertEqual(c.get("approved", 0), d["calls"][k])
            self.assertEqual(c.get("entered", 0), d["calls"][k])
            self.assertEqual(c.get("queries", 0)+c.get("identification", 0), d["calls"][k])
            self.assertEqual(c.get("interruptions", 0), d["calls"][k]+c.get("denied", 0))
            if k != "none":
                self.assertEqual(c["model_calls"], c["interruptions"]+NTEST)
        self.assertEqual(d["calls"]["none"]+d["calls"]["deny"], 0)
        self.assertEqual(d["operations"]["deny"]["denied"], NTEST)
        self.assertEqual(d["totals"]["deny"], d["totals"]["none"])
        n = sum(d["calls"].values())
        self.assertEqual(d["sent_bytes"], NTEST*(6*len(ARMS)+PERMUTATIONS)+n)
        self.assertEqual(d["received_bytes"], NTEST*(1+len(ARMS))+n)
        self.assertEqual(self.lock["sent_bytes"], NTRAIN*7)
        self.assertEqual(self.lock["received_bytes"], NTRAIN*5)

    def test_prices(self):
        self.assertEqual(derive(self.lock, self.data), json.loads((HERE/"derived.json").read_text()))
        self.assertEqual(self.data["limits"]["none"]["hits"], 22)
        self.assertEqual(self.data["limits"]["none"]["utility"], 313302)
        for k in ARMS:
            info = self.data["limits"][k]
            for mode in ("mode", "utility"):
                scores = self.data["totals"][k][mode]
                self.assertEqual(scores["utility"], PRICE*scores["hits"]+scores["sum_f"])
                self.assertLessEqual(scores["utility"], info["utility"])
                self.assertLessEqual(scores["hits"], info["hits"])
                pair = self.data["paired"][k][mode]
                self.assertEqual(sum(pair.values()), NTEST)
                self.assertEqual(pair["both"]+pair["gained"], scores["hits"])
                self.assertEqual(pair["both"]+pair["lost"], self.data["totals"]["none"][mode]["hits"])
