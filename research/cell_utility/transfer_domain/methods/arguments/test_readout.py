import json
import unittest
from prefix import root
from .values import HERE,DIM


class Readout(unittest.TestCase):
    def test_value_records(self):
        r = json.loads((HERE/"readout.json").read_bytes())
        fit = json.loads((HERE/"value_fit.json").read_bytes())
        self.assertEqual(r["training"],root(fit))
        self.assertEqual(fit["parameters"],DIM*(fit["prior"]["constants"]+fit["prior"]["keys"]))
        ref = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(r["parent"],root(ref))
        for key in ("dev","test"):
            p = r[key]
            d = ref[key]["cases"]["all"]
            self.assertEqual(p["calls"],d["calls"]-d["empty"])
            self.assertEqual(p["fields"],d["fields"])
            self.assertEqual(p["stats"]["backoff"]["nonempty_correct"]+d["empty"],d["backoff_complete"])
            for m,a in p["stats"].items():
                self.assertEqual(a["correct"]+a["wrong"]+a["abstain"],p["fields"])
                self.assertLessEqual(a["nonempty_correct"],a["full_proposed"])
                self.assertLessEqual(a["nonempty_correct"]+d["empty"],d["dictionary_complete"])
            self.assertEqual(p["passed"],p["point"] and all(
                t["adjusted"][0]>0 for t in p["paired"].values()))
        self.assertTrue(r["dev"]["passed"])
        self.assertFalse(r["test"]["passed"])
