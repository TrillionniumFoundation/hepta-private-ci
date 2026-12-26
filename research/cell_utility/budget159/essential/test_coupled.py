from fractions import Fraction as F
from unittest import TestCase
from .coupled import HERE,lookup,read


class Paired(TestCase):
    def test_no_guess(self):
        leaves = [(((0,k),),k) for k in range(3)]
        self.assertEqual(lookup({0:1,2:0},leaves),1)
        for history,paths in (({2:1},leaves),({0:1},leaves+[((),1)])):
            with self.assertRaises(ValueError):
                lookup(history,paths)

    def test_result(self):
        r = read(HERE,"results.json")
        c = read(HERE,"coupled.json")
        self.assertEqual((r["trace"],r["seed"]),(c["trace"],c["seed"]))
        self.assertFalse(r["passed"])
        self.assertEqual(r["overlap"],dict(previous=656,extra=20384,unique=2048,common=0))
        used = r["counts"]["used"]
        self.assertEqual(used["total"],729*2048)
        self.assertEqual(used["paid_more"]+used["earlier"],0)
        self.assertEqual((used["fewer"],used["saving"],used["fallback"]),(7533,29,18))
        for law,v in c["law"].items():
            original = r["law"][law]
            self.assertFalse(original["checks"]["calls"])
            self.assertEqual(original["changes"]["calls_up"],1)
            self.assertTrue(v["passed"])
            self.assertEqual(v["changes"]["mean_up"],28)
            self.assertEqual(v["changes"]["calls_up"]+v["changes"]["calls_down"],0)
            e = v["separate_minus_coupled"]["calls"]
            self.assertGreater(F(e["sum_exact"]),0)
            self.assertLess(e["max_abs"],2e-15)
            self.assertGreater(v["paired"][0],0.)
