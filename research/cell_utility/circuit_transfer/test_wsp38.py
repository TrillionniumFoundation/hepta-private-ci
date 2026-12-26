import json
import os
from pathlib import Path
import unittest
import wsp38_review as v


class Review(unittest.TestCase):
    def test_proposal(self):
        x = json.loads(Path(__file__).with_name("pfg38_result.json").read_bytes())
        self.assertLess(v.pfg(x),2**-36)
        x["cases"][-1]["certifies_effective_saved_delta"] = True
        self.assertRaises(ValueError,v.pfg,x)

    def test_fraction_mismatch(self):
        self.assertRaises(ValueError,v.metric,dict(J="0",mean="1",cvar="4",calls="1"))

    @unittest.skipUnless(os.getenv("R37"),"upstream fit evidence")
    def test_all(self):
        r = v.summarize(Path(os.environ["R37"]))
        self.assertEqual(r,json.loads(Path(__file__).with_name("wsp38_review.json").read_bytes()))
        self.assertEqual(r["qualifying_gains"]["direct"]["training_pass"],3)
        self.assertEqual(sum(v["selection_pass"] for v in r["qualifying_gains"].values()),0)
