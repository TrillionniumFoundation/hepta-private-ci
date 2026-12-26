import hashlib
from pathlib import Path
import json
from unittest import TestCase

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_bytes())


class MainEvidence(TestCase):
    def test_lock(self):
        lock = read("choices.json")
        for file,h in lock["source"].items():
            self.assertEqual(hashlib.sha256((HERE/file).read_bytes()).hexdigest(),h)
        actual = read("../../../recheck/milestone24.json")["rebuilt"]
        self.assertEqual(lock["records"]["primary"]["squared"],actual["squared"])
        self.assertEqual(lock["overlap"],dict(previous=656,additional=20384,unique=2048,common=0))
        self.assertEqual(lock["tree_counts"]["primary_prefix"],2048)
        self.assertEqual(lock["tree_counts"]["primary_states"],7752)
        self.assertEqual(lock["tree_counts"]["parent_states"],12974)
        self.assertFalse(lock["upstream_validation"])

    def test_gates(self):
        r = read("results.json")
        self.assertEqual(r["choices"]["sha256"],hashlib.sha256((HERE/"choices.json").read_bytes()).hexdigest())
        self.assertFalse(r["passed"] or r["deployments"] or r["real_users"] or r["rewards"])
        for law,x in r["law"].items():
            for end in ("","_cut"):
                comparator = x["changes"]["primary"+end]
                self.assertFalse(comparator["passed"])
                self.assertEqual(comparator["checks"],dict(J=False,calls=True,risk=True,mean=False))
                self.assertEqual(comparator["counts"]["changed"],469 if end else 702)
                self.assertEqual(comparator["counts"]["calls_up"],0)
                self.assertEqual(comparator["paired"][1]<0,bool(end) or law=="independent")
                old,new = [x["values"][m+end] for m in ("parent","primary")]
                for key in ("mean","calls","pooled_CVaR95","J"):
                    self.assertLess(new[key][1],old[key][0])
                for y in (old,new):
                    p = {k:v[0] for k,v in y.items()}
                    self.assertAlmostEqual(p["J"],p["mean"]-p["pooled_CVaR95"]/4-p["calls"]/100,13)
