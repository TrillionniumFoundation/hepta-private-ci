from hashlib import sha256
from unittest import TestCase
from .scan import HERE,read


class FixedOutcome(TestCase):
    def test_reversal(self):
        r = read(HERE,"results.json")
        for k,v in r["source"].items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),v)
        self.assertEqual(r["seed"],(HERE/"seed.txt").read_text().strip())
        self.assertEqual(r["overlap"],dict(previous=656,additional=18336,unique=2048,common=0))
        self.assertEqual(r["trees"]["primary_prefix"],2048)
        self.assertEqual(r["trees"]["free_prefix"],2048)
        self.assertFalse(r["passed"])
        for law in r["law"].values():
            for k,n in (("primary",44),("primary_cut",20)):
                d = law["changes"][k]
                self.assertEqual(d["counts"]["changed"],n)
                self.assertEqual(d["checks"],dict(calls=True,mean=False,J=False,risk=True))
                self.assertLess(d["paired"][0],0)
                self.assertGreater(d["paired"][1],0)
                self.assertFalse(d["passed"])
