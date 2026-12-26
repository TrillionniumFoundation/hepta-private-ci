from hashlib import sha256
from pathlib import Path
import unittest
import json


class Tests(unittest.TestCase):
    def test_counts(self):
        here = Path(__file__).resolve().parent
        s = json.loads((here/"connect_eval.json").read_bytes())
        t = json.loads((here/"connect.json").read_bytes())
        for spec in s["pins"],t["inputs"]:
            for p,d in spec.items():
                self.assertEqual(sha256((here/p).read_bytes()).hexdigest(),d)
        for k,rows in (("airline",4421),("retail",16611)):
            r = s[k]
            for model,result in r["all"].items():
                self.assertEqual(result["rows"],rows)
                for group in "folds","sources":
                    for name,value in result.items():
                        self.assertEqual(sum(a[model][name] for a in r[group]),value)
                for field,measure in (("steps","correct"),("complete","exact")):
                    self.assertEqual(result[measure],sum(row[field][model] for row in r["tasks"]))
                if model!="main":
                    for w,measure in (("step","correct"),("full","exact")):
                        delta = r["paired"][model][w]
                        self.assertEqual(result[measure],delta["shared"]+delta["lost"])
                        self.assertEqual(r["all"]["main"][measure],delta["shared"]+delta["added"])
            self.assertFalse(r["quality"])
            for fold in t[k]:
                for model in ("main","plus","prior"):
                    m = fold["methods"][model]
                    self.assertEqual(len(m["trace"]),4)
                    self.assertTrue(all(abs(z["gain"]-z["after"]+z["before"])<1.e-7 for z in m["trace"]))
        self.assertEqual(s["retail"]["digest"]["plus"],s["retail"]["digest"]["main"])
