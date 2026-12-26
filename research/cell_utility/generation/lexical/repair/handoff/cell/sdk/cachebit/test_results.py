"""Compare the two frozen studies with no local simulator or SDK."""
import json
from pathlib import Path
import unittest

from ..observation.model import PRICE, NTEST, NTRAIN
from .model import ARMS, RECOVER, ENCODERS


class Outcomes(unittest.TestCase):
    def setUp(self):
        self.here = Path(__file__).resolve().parent
        self.lock = json.loads((self.here/"lock.json").read_text())
        self.data = json.loads((self.here/"results.json").read_text())
        self.prior = json.loads((self.here.parent/"observation/results.json").read_text())

    def test_charges(self):
        d, lock = self.data, self.lock
        self.assertEqual(lock["unchanged"], NTRAIN+1)
        self.assertEqual(lock["setup"]["entered"], 3)
        self.assertEqual(lock["training"]["entered"], 2*NTRAIN)
        self.assertEqual(lock["table_bytes"], len(ENCODERS)*3)
        self.assertEqual(lock["sent"], 6+5*NTRAIN+lock["table_bytes"])
        self.assertEqual(lock["received"], 7+4*NTRAIN)
        self.assertEqual(d["unchanged"], NTEST*len(ARMS))
        self.assertEqual(d["sent"], 1+sum(x["sent"] for x in d["wire"].values()))
        self.assertEqual(d["received"], 1+NTEST+sum(x["received"] for x in d["wire"].values()))
        for k in ARMS:
            row = d["operations"][k]
            self.assertEqual(row["tasks"], NTEST)
            calls = d["calls"][k]
            self.assertEqual(row.get("approved", 0), calls)
            self.assertEqual(sum(row.get(z, 0) for z in ("identify", "line", "usage")), calls)
            self.assertEqual(row.get("interruptions", 0), calls+row.get("denied", 0))
            self.assertEqual(d["wire"][k]["sent"], NTEST*(4+int(k == "C"))+calls)
            self.assertEqual(d["wire"][k]["received"], NTEST+calls)
            if k in RECOVER:
                self.assertEqual(row["usage"], NTEST)
            if k == "limited" or k in RECOVER:
                self.assertEqual(row["miss"], NTEST)
        self.assertEqual(d["calls"]["deny"]+d["calls"]["none"], 0)
        self.assertEqual(d["operations"]["deny"]["denied"], NTEST)
        self.assertEqual(d["operations"]["limited"]["fallback"], NTEST)
        self.assertEqual(d["calls"]["limited"], 2*NTEST)

    def test_predictions(self):
        d = self.data
        for k, expected in d["checks"].items():
            self.assertEqual(expected, NTEST*(2 if k == "correct_projection" else 1))
        for k, z in d["totals"].items():
            self.assertEqual(z["utility"], PRICE*z["hits"]+z["sum_f"])
            for ref, p in d["paired"][k].items():
                self.assertEqual(sum(p.values()), NTEST)
                self.assertEqual(p["both"]+p["gained"], z["hits"])
                self.assertEqual(p["both"]+p["lost"], d["totals"][ref]["hits"])
            if k in ENCODERS:
                self.assertLessEqual(z["hits"], d["limits"][k]["hits"])
                self.assertLessEqual(z["utility"], d["limits"][k]["utility"])
                continue
            ref = "UD" if k in RECOVER+("two", "full") else "none" if k == "limited" else k
            self.assertEqual(z, self.prior["totals"][ref]["utility"])
        oracle = d["limits"]["any_bit"]
        self.assertLessEqual(oracle["joint"]["utility"], 473286)
        self.assertLessEqual(oracle["exact"]["hits"], 32)
        for k in ENCODERS:
            self.assertLessEqual(d["limits"][k]["hits"], oracle["exact"]["hits"])
            self.assertLessEqual(d["limits"][k]["utility"], oracle["joint"]["utility"])
