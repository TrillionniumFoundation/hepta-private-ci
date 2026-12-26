from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import unittest


class TestArtifact(unittest.TestCase):
    def test_records(self):
        here = Path(__file__).resolve().parent
        s = json.loads((here/"signed.json").read_bytes())
        fit = json.loads((here.parents[1]/"variation/var_train.json").read_bytes())
        for name,expected in s["pins"].items():
            self.assertEqual(sha256((here/name).read_bytes()).hexdigest(),expected)
        for domain,count in (("airline",4421),("retail",16611)):
            self.assertEqual(sum(f["rows"] for f in s[domain]),count)
            self.assertEqual(len(s[domain]),5)
            for f,ref in zip(s[domain],fit[domain]["parts"],strict=True):
                self.assertEqual(f["weights"][:2],[ref["vocab"]["arms"][key]["sha"]
                                                  for key in ("direct","bp")])
                self.assertEqual(sum(f[k] for k in ("any_menu","correct","selected","exact")),0)
                self.assertEqual(len(f["proofs"]),2)
                for parity,(box,proofs) in enumerate(zip(f["bounds"],f["proofs"],strict=True)):
                    self.assertEqual(len(proofs),6)
                    for j,p in enumerate(proofs):
                        self.assertTrue(all(0<=k<68 for k in p["points"]))
                        self.assertEqual(len(set(zip(p["points"],p["rivals"],strict=True))),3)
                        self.assertTrue(all(Fraction(v)>=0 for v in p["weights"]))
                        self.assertEqual(abs(box[j//2][j%2]),float(Fraction(p["bound"])))
