from fractions import Fraction as F
from pathlib import Path
from unittest import TestCase

from .run import read, pin

HERE = Path(__file__).resolve().parent


class Fresh(TestCase):
    def test_references(self):
        lock = read(HERE,"choices.json")
        note = read(HERE.parents[2]/"recheck","milestone25.json")
        for k,v in lock["source"].items():
            self.assertEqual(pin((HERE/k).read_bytes()),v)
        self.assertEqual(lock["overlap"],dict(previous=656,additional=22432,unique=4096,common=0))
        self.assertEqual(lock["records"]["primary"]["word"],note["training"]["word"])
        self.assertEqual(lock["records"]["free"]["bytes"],note["candidate"])
        self.assertEqual(lock["tree_counts"]["primary_prefix"],4096)
        self.assertEqual(lock["tree_counts"]["primary_changed"],43)
        self.assertEqual(lock["tree_counts"]["free_changed"],1397)

    def test_decisions(self):
        r = read(HERE,"results.json")
        self.assertEqual(r["choices"],pin((HERE/"choices.json").read_bytes()))
        self.assertFalse(r["passed"])
        self.assertEqual((r["real_users"],r["rewards"],r["deployments"]),(0,0,0))
        for law in ("independent","learned"):
            for v,n in [("",43),("_cut",20)]:
                d = r["law"][law]
                row = d["changes"]["primary"+v]
                self.assertFalse(row["passed"])
                self.assertLess(row["paired"][0],0)
                self.assertGreater(row["paired"][1],0)
                self.assertEqual(row["counts"]["calls_up"],0)
                self.assertEqual(row["counts"]["changed"],n)
                self.assertEqual(row["checks"],dict(calls=True,risk=True,J=False,mean=False))
                for key in ("mean","J","calls","pooled_CVaR95"):
                    self.assertLess(F(d["values"]["primary"+v][key][1]),
                                    F(d["values"]["parent"+v][key][0]))
