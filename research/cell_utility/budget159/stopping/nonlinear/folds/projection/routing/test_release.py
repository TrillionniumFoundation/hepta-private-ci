from hashlib import sha256
import json
from pathlib import Path
import unittest


class TestEvaluation(unittest.TestCase):
    def test_permission_pairs(self):
        here = Path(__file__).resolve().parent
        result = json.loads((here/"routed.json").read_bytes())
        fits = json.loads((here/"routes.json").read_bytes())
        for pins in (result["pins"],fits["inputs"]):
            for name,digest in pins.items():
                self.assertEqual(digest,sha256((here/name).read_bytes()).hexdigest())
        for dom,n in (("airline",4421),("retail",16611)):
            self.assertEqual(sum(p["task"]["host"]["rows"] for p in result[dom]),n)
            for p in result[dom]:
                for method,r in p["task"].items():
                    self.assertEqual(r["pair_errors"],0 if method=="host" else r["rows"])
                    self.assertEqual(p["denied"][method]["active"],
                                     0 if method=="host" else r["active"])
                for m in ("always","end","syntax","host"):
                    for k in ("active","correct","selected","exact","missed"):
                        self.assertEqual(p["task"][m][k],p["task"]["always"][k])
                for lab in ("ordinary","hair","story","mutants","denied"):
                    row = p[lab]["host"]
                    for k in ("active","changed","peak","kl"):
                        self.assertEqual(row[k],0)
                self.assertGreater(p["hair"]["end"]["active"],0)
                self.assertGreater(p["mutants"]["hard"]["changed"],0)
