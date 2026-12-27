from hashlib import sha256
from unittest import TestCase
from fractions import Fraction as F
import json
from prefix import encoded
from .run import HERE,lock
from .codec import FORMATS


class Test(TestCase):
    def test_records(self):
        data = json.loads((HERE/"results.json").read_bytes())
        timings = json.loads((HERE/"timing.json").read_bytes())
        self.assertEqual(data["source"],lock())
        prev = json.loads((HERE.parent/"direct_cancel_graph/fit.json").read_bytes())
        self.assertTrue(all(t["commitment"]==sha256(encoded(data["results"])).hexdigest() for t in timings))
        for name,row in data["results"].items():
            plans = prev["training"]["panels"][name]
            total = plans["labels"]["cell_unique"]
            gain = F(row["gain_rounded"])
            for fmt in FORMATS:
                for root in range(8):
                    state = row["methods"][fmt][str(root)]
                    self.assertEqual(state["requests"],56)
                    self.assertEqual(state["acks"],56)
                    self.assertEqual(state["reply"],266)
                    self.assertEqual(state["bytes"],sum(state["incident"])//2)
                    self.assertEqual(state["bytes"],state["incident"][root])
                    if fmt=="counts":
                        self.assertEqual(state["bytes"],644)
                        self.assertEqual(state["exposed"],0)
                        continue
                    own = sum(map(sum,plans["trained"][root].values()))
                    self.assertEqual(state["exposed"],total-own)
                    if gain>0 and state["delta"]>0:
                        self.assertEqual(F(state["cap"])*state["delta"],gain)
                    else:
                        self.assertIsNone(state["cap"])
