from hashlib import sha256
from statistics import mean
from unittest import TestCase

from .report import HERE,NAMES,read


class Results(TestCase):
    def test_locked(self):
        result = read("results.json")
        self.assertEqual(read("source.json"),result["source"])
        for name,digest in result["source"].items():
            self.assertEqual(sha256((HERE/name).read_bytes()).hexdigest(),digest)
        passed = []
        for value in result["domains"].values():
            for panel in value["panels"].values():
                margins = panel["margins"]
                records = panel["records"]
                for k,delta in margins.items():
                    self.assertAlmostEqual(records["correct"]["mean"]["charged"]-
                                           records[k]["mean"]["charged"],delta)
                self.assertEqual(panel["passed"],max(margins.values())<0)
                passed.append(panel["passed"])
        self.assertEqual(result["success"],all(passed))

    def test_paths(self):
        for d,value in read("results.json")["domains"].items():
            k = value["manifest"]["k"]
            for key,path in value["orders"].items():
                self.assertEqual(len(path),k)
                self.assertEqual(path[-1],(1<<k)-1)
                self.assertEqual([x.bit_count() for x in path],list(range(1,k+1)))
                if not key.endswith("_static"):
                    self.assertTrue(all(not a&~b for a,b in zip(path,path[1:])))
            for obj in value["decisions"].values():
                self.assertAlmostEqual(obj["upper"]-obj["mean"],obj["gap"])
            for panel in value["panels"].values():
                self.assertEqual(set(panel["records"]),set(NAMES))
                for name,r in panel["records"].items():
                    self.assertEqual(len(r["trace"]),k)
                    self.assertAlmostEqual(r["mean"]["rows"],mean(x[0] for x in r["trace"]))
                    self.assertAlmostEqual(r["mean"]["charged"],mean(x[1] for x in r["trace"]))
                    self.assertEqual(r["trace"][(k+1)//2-1][1],r["half"]["charged"])
                    if not name.endswith("_static"):
                        self.assertLessEqual(r["mean"]["correct"],panel["hindsight"]["correct"]["mean"]+1e-14)
