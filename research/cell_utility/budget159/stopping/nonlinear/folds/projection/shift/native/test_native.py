from hashlib import sha256
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


class Checks(unittest.TestCase):
    def test_binding(self):
        record = json.loads((HERE/"shift_c.json").read_bytes())
        for name,pin in record["pins"].items():
            self.assertEqual(sha256((HERE/name).read_bytes()).hexdigest(),pin)

    def test_probes(self):
        record = json.loads((HERE/"shift_c.json").read_bytes())
        params = json.loads((HERE.parent/"shifts.json").read_bytes())
        prior = json.loads((HERE.parent/"shifts_eval.json").read_bytes())
        for dom in ("airline","retail"):
            self.assertEqual(len(record[dom]),5)
            self.assertEqual(sum(r["rows"] for r in record[dom]),
                             4421 if dom=="airline" else 16611)
            for k,r in enumerate(record[dom]):
                self.assertTrue(0<r["unique"]<=r["rows"])
                self.assertEqual(set(r["arms"]),{"protected_direct","protected_bp"})
                for name,z in r["arms"].items():
                    baseline = prior[dom][k]["arms"][name]["static"]
                    self.assertEqual((z["different"],z["nonaction"],z["distinct_differences"]),(0,0,0))
                    self.assertEqual(z["confirmed"],r["rows"])
                    self.assertEqual((z["correct"],z["exact"]),(baseline["correct"],baseline["exact"]))
                    self.assertGreater(z["min_reference_gap"],2*z["max_error"])
                    self.assertGreater(z["min_gap_after_error"],0)
                    self.assertEqual(z["changes"],[part["changed"] for part in
                                      params[dom]["folds"][k][name]["ungated"]])
