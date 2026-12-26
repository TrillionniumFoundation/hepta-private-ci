"""Arithmetic checks of disclosed aggregates and comparison to the previous model."""
from pathlib import Path
import json
import unittest

from ..observation.model import NTRAIN, NTEST, PRICE
from .codec import ARMS, MAPS, STREAMS, width


class Aggregate(unittest.TestCase):
    def setUp(self):
        here = Path(__file__).resolve().parent
        self.lock = json.loads((here/"lock.json").read_text())
        self.data = json.loads((here/"results.json").read_text())
        self.prior = json.loads((here.parent/"cachebit/results.json").read_text())

    def test_cardinality(self):
        s = self.lock["structure"]
        for k in ("shared", "blind", "sender"):
            sizes = s["sizes"] if k == "shared" else [s[k]]
            self.assertEqual(self.lock["domain"][k]["maximum"], width(max(sizes)))
            self.assertEqual(self.lock["domain"][k]["minimum"], width(min(sizes)))
        self.assertTrue(all(c["tested"] == 24 for c in self.lock["domain"].values()))
        self.assertEqual(self.lock["setup"]["entered"], 3)
        self.assertEqual(self.lock["training"]["entered"], 2*NTRAIN)
        size = sum(c["encoder_bytes"]+1 for c in self.lock["tables"].values())
        self.assertEqual(self.lock["sent"], 6+NTRAIN*5+size)
        self.assertEqual(self.lock["received"], 7+NTRAIN*4)

    def test_predictions(self):
        d = self.data
        self.assertEqual(d["unchanged"], len(ARMS)*NTEST)
        for k in ARMS:
            c = d["operations"][k]
            self.assertEqual(c["tasks"], NTEST)
            self.assertEqual(c["interruptions"], c.get("approved", 0)+c.get("denied", 0))
            score = d["totals"][k]
            self.assertEqual(score["utility"], PRICE*score["hits"]+score["sum_f"])
            if k in MAPS or k == "raw":
                self.assertEqual(d["identical"][k], NTEST)
                self.assertEqual(score, self.prior["totals"]["full"])
            pair = d["vs_raw"][k]
            self.assertEqual(sum(pair.values()), NTEST)
            self.assertEqual(pair["both"]+pair["gained"], score["hits"])
            self.assertEqual(pair["both"]+pair["lost"], d["totals"]["raw"]["hits"])
        self.assertEqual(d["totals"]["deny"], self.prior["totals"]["none"])
        self.assertEqual(d["operations"]["deny"].get("entered", 0), 0)

    def test_wire(self):
        d = self.data
        for k in ("reason", *STREAMS):
            c = d["batches"][k]
            self.assertEqual(c["payload"], (c["bits"]+7)//8)
            self.assertEqual(c["frame"], c["payload"]+2)
            if k in STREAMS:
                self.assertEqual(c["bits"], d["operations"][k]["reply_bits"])
                self.assertEqual(d["wire"][k], {"sent": 6*NTEST, "received": 3*NTEST})
        self.assertEqual(d["batch_received"], sum(c["frame"] for c in d["batches"].values()))
        self.assertEqual(d["sent"], 1+sum(c["sent"] for c in d["wire"].values()))
        self.assertEqual(d["received"], 1+NTEST+sum(c["received"] for c in d["wire"].values()))
