from hashlib import sha256
from pathlib import Path
import json
import unittest


class Tests(unittest.TestCase):
    def test_all_rows(self):
        here = Path(__file__).resolve().parent
        train,report = [json.loads((here/f).read_bytes()) for f in ("three.json","three_eval.json")]
        for docs in (train["pins"],report["inputs"]):
            for f,digest in docs.items():
                self.assertEqual(sha256((here/f).read_bytes()).hexdigest(),digest)
        for name,n in (("airline",4421),("retail",16611)):
            row = report[name]
            for key,result in row["all"].items():
                self.assertEqual(result["rows"],n)
                for frame in ("folds","sources"):
                    for a,value in result.items():
                        self.assertEqual(sum(r[key][a] for r in row[frame]),value)
                for a,b in (("steps","correct"),("complete","exact")):
                    self.assertEqual(sum(r[a][key] for r in row["tasks"]),result[b])
            self.assertFalse(row["quality"])
            for model,pairs in row["pairs"].items():
                for other,delta in pairs.items():
                    for source in ("correct","exact","selected"):
                        self.assertEqual(delta[source],row["all"][model][source]-row["all"][other][source])
                    self.assertEqual(delta["original"]+delta["new"],delta["correct"])
            self.assertEqual(row["pairs"]["main"]["bp3"]["meets"],name=="retail")
            for fold in train[name]:
                self.assertEqual(fold["main"]["channels"],fold["base"]["channels"])
                self.assertEqual(fold["rediscover"]["input"],2007)
                self.assertEqual(fold["rediscover"]["active"],391)
                for key in ("main","static","linear","rediscover"):
                    self.assertEqual(len(fold[key]["without"]),3)
                for v in fold["rediscover"]["trace"]:
                    self.assertLess(abs(v["after"]-v["before"]-v["gain"]),1e-7)
