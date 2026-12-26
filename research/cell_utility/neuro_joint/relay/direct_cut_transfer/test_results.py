from hashlib import sha256
from unittest import TestCase

from prefix import root
from .report import HERE,read


class TransferTests(TestCase):
    def test_locks(self):
        train = read("training.json")
        self.assertEqual(root(train),read("results.json")["training"])
        self.assertEqual(train["source"],read("source.json"))
        for name,digest in train["source"].items():
            self.assertEqual(sha256((HERE/name).read_bytes()).hexdigest(),digest)
        for size,modes in train["models"].items():
            self.assertEqual(len(modes),7)
            for m in modes.values():
                self.assertEqual(m["units"],m["capacity"]-m["certificate"]["flow"])
                self.assertEqual(m["units"]/m["scale"],m["net"])
                self.assertLessEqual(m["enabled"],m["observed"])
                if size!="all":
                    self.assertEqual(m["cost"]["paired_trials"],24*int(size))

    def test_held_cost(self):
        output = read("results.json")
        flags = []
        for p in output["panels"].values():
            for cap,r in p["scores"].items():
                self.assertEqual(len(r),8)
                for v in r.values():
                    self.assertLessEqual(v["switches"],v["seen"])
                    self.assertLessEqual(v["seen"],v["n"])
                    self.assertEqual(v["actual"],10*(v["wins"]-v["losses"])-v["switches"])
                    self.assertLessEqual(v["low"],v["mean"])
                    self.assertLessEqual(v["mean"],v["high"])
                    self.assertLessEqual(v["low"],p["ceiling"])
                    self.assertLessEqual(v["fixed"],v["maximum"])
                    self.assertLessEqual(v["maximum"],v["switches"])
                    self.assertEqual(v["identity_bounds"][1]-v["identity_bounds"][0],
                                     10*(v["switches"]-v["fixed"]))
            primary = p["matched"]["4"]
            self.assertEqual(primary["passed"],min(primary["differences"].values())>0)
            flags.append(primary["passed"])
        self.assertEqual(output["success"],all(flags))
