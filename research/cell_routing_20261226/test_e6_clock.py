"""Independent sanity checks for the public five-arm bounds."""
from fractions import Fraction as F
from pathlib import Path
import json
import os
import unittest

from e6_clock import ARMS,LAWS,audit,bound,budget,empirical,load,totals


class Certificate(unittest.TestCase):
    def test_price_and_cap(self):
        result = json.loads(Path(__file__).with_name("e6_clock.json").read_bytes())
        a = result["call_saving"]
        self.assertGreater(F(a["price"]),0)
        self.assertEqual(len(a["slacks"]),25)
        self.assertEqual(set(a["attainers"]),{k for k,v in a["slacks"].items() if not F(v)})
        self.assertGreaterEqual(min(map(F,a["slacks"].values())),0)
        self.assertEqual(F(a["direct_iid"])+F(a["gated_adam_iid"]),1)
        x,y,c,d = map(F,a["guaranteed_vector"])
        self.assertEqual(x,0)
        self.assertGreater(y,0)
        self.assertEqual(min(c,d)+F(a["gap"]),F(a["upper"]))
        self.assertTrue(0<=F(a["gap"])<F(1,10**24))
        for law in LAWS:
            v = result["separation"][law]
            self.assertEqual(2*F(v["max_activation"])-1,F(v["max_ood_to_iid"]))
            self.assertTrue(all(v["pooled"][a]["mean"][1]<0 for a in ARMS[1:]))


@unittest.skipUnless("CLOCK_DATA" in os.environ,"public clock directory required")
class Public(unittest.TestCase):
    def setUp(self):
        self.root = Path(os.environ["CLOCK_DATA"])
        self.files = load(self.root)

    def test_rebuild(self):
        saved = json.loads(Path(__file__).with_name("e6_clock.json").read_bytes())
        self.assertEqual(saved,audit(self.root))

    def test_overstates(self):
        s = self.files["EMPIRICAL_POOLED_ENCLOSURES.json"]
        s["rows"][0]["J"][1]="1"
        with self.assertRaises(ValueError):
            empirical(self.files)
        d = self.files["CLOCK_RUN_PUBLIC_RECEIPT.json"]["counts"]
        d["native_clock_gate_returns"]-=1
        with self.assertRaises(ValueError):
            totals(self.files)
        f = self.files["THREE_STUDY_ERROR_BUDGET.json"]
        f["rows"][0]["allocated_failure_allowance"]="1/40"
        with self.assertRaises(ValueError):
            budget(f)

    def test_better_unsupported_arm(self):
        v,_ = empirical(self.files)
        v["independent","ood","adam"]["calls"]=(F(),F())
        with self.assertRaises(ValueError):
            bound(v)


if __name__=="__main__":
    unittest.main()
