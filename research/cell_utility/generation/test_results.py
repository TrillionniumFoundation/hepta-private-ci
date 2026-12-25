import json
import unittest

from prefix import root
from .counts import HERE,MODEL


class Result(unittest.TestCase):
    def test_identities_and_bytes(self):
        a = json.loads((HERE/"counts.json").read_bytes())
        b = json.loads((HERE/"results.json").read_bytes())
        a.pop("cpu_ns")
        self.assertEqual(root(a),b["training"])
        self.assertEqual(a["cells_checked"],MODEL[0]*MODEL[1])
        self.assertEqual(a["dense_i32"],4*8*a["cells_checked"])
        self.assertEqual(sum(row[2] for row in a["counts"]),a["steps"])
        self.assertEqual(sum(row[1] for row in a["counts"]),a["responses"])
        self.assertTrue(all((size-12)%8==0 for size in a["bytes"]))
        self.assertEqual(len(b["measurements"]),2)

    def test_loss(self):
        b = json.loads((HERE/"results.json").read_bytes())
        for name,d in b["panels"].items():
            n = d["counts"]
            self.assertEqual(n["targets"],n["bytes"]+n["responses"])
            self.assertEqual(n["responses"],24363 if name=="dev" else 42297)
            q = n["seen_targets"]/n["targets"]
            for k,s in d["scores"].items():
                self.assertAlmostEqual(s["bps"],q*s["seen"]+(1-q)*s["unseen"])
                self.assertAlmostEqual(s["bps"],s["bpb"]*n["bytes"]/n["targets"])
            for k,c in d["comparisons"].items():
                self.assertAlmostEqual(c["delta"],d["scores"][k]["macro"]-d["scores"]["primary"]["macro"])
                self.assertEqual(c["passed"],c["adjusted"][0]>0)
        self.assertFalse(b["passed"])
