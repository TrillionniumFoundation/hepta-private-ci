from hashlib import sha256
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


class Tests(unittest.TestCase):
    def test_records(self):
        lock,result = (json.loads((HERE/f).read_bytes()) for f in ("risk.json","risk_eval.json"))
        for obj in (lock,result):
            for f,d in obj["pins"].items():
                self.assertEqual(sha256((HERE/f).read_bytes()).hexdigest(),d)
        for name,n,delta in (("airline",4421,-80),("retail",16611,-254)):
            r = result[name]
            self.assertEqual(r["comparison"]["main"]["selected"],delta)
            self.assertEqual(r["comparison"]["main"]["exact"],2)
            self.assertFalse(r["pass"])
            for m,record in r["all"].items():
                self.assertEqual(record["rows"],n)
                for sub in ("folds","sources"):
                    for k,v in record.items():
                        self.assertEqual(sum(q[m][k] for q in r[sub]),v)
                for metric,key in (("exact","complete"),("correct","steps")):
                    self.assertEqual(sum(row[key][m] for row in r["tasks"]),record[metric])
            for fold in lock[name]:
                self.assertEqual(set(fold),{"25","50","100"})
                for key,fit in fold.items():
                    a = int(key)/100
                    self.assertEqual(len(fit["curve"]),24)
                    self.assertEqual(fit["lower"],max(t["lower"] for t in fit["curve"]))
                    self.assertEqual(fit["upper"],min(t["upper"] for t in fit["curve"]))
                    self.assertEqual(fit["upper"],fit["curve"][fit["iteration"]-1]["upper"])
                    self.assertGreaterEqual(fit["gap"],0)
                    for t in fit["curve"]:
                        upper = (1-a)*t["error"]+a*fit["rows"]/fit["trials"]*t["max_sum"]+t["regularizer"]
                        self.assertAlmostEqual(upper,t["upper"])
                        self.assertLessEqual(t["violated"],2*t["max_sum"])
