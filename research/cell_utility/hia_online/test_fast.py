import hashlib
import json
from statistics import median
import unittest
from .check import HERE
from .fast import count,designs,CASES
from .specialize import VERSIONS,generate


class Optimized(unittest.TestCase):
    def test_material(self):
        r = json.loads((HERE/"fast_results.json").read_bytes())
        old = json.loads((HERE/"joint_results.json").read_bytes())
        self.assertEqual(generate("rows"),(HERE/"rows.hepta").read_bytes())
        for k in VERSIONS:
            m = r["code"][k]
            self.assertEqual(hashlib.sha256(generate(k)).hexdigest(),m["source"])
            self.assertEqual((m["panel"],m["compiler"],m["cases"],m["rejected"]),
                             (old["panel"],old["compiler"],27,12))
            self.assertFalse(m["build"]["fallback_used"] or m["build"]["python_emitter_used"])
        with self.assertRaises(ValueError):
            generate("other")

    def test_densities(self):
        r = json.loads((HERE/"fast_results.json").read_bytes())
        for k,t in designs().items():
            self.assertEqual(count(t),r["tasks"][k])
        z = r["tasks"]["intercept-8000"]
        self.assertEqual(z["empty"],z["rows"])
        self.assertEqual(z["back_savings"],z["back_products"])
        self.assertEqual(z["row_savings"],z["updates"])

    def test_primary(self):
        r = json.loads((HERE/"fast_results.json").read_bytes())
        for runs in (r["trials"],r["recheck"]):
            self.assertEqual([tuple(t["order"]) for t in runs],[VERSIONS,VERSIONS[::-1]])
            for row in runs:
                for label in CASES:
                    ns = {k:v["solve"][label] for k,v in row["times"].items()}
                    self.assertEqual(set(map(len,ns.values())),{21})
                    self.assertEqual(len(row["numpy_ns"][label]),21)
                    self.assertEqual(row["ratios"][label],median(ns["original"])/median(ns["rows"]))
        self.assertEqual(r["primary"],all(r["ratios"]["pooled"]>=2 for r in r["trials"]))
