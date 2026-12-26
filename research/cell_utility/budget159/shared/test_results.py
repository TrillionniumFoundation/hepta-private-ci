from hashlib import sha256
from itertools import product
from unittest import TestCase
from ..causal.tree import cut
from ..reproduce import read
from .fit import safe
from .train import HERE


class SharedEvidence(TestCase):
    def test_freeze(self):
        lock = read(HERE,"lock.json")
        for k,v in lock["source"].items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),v,k)
        s = lock["statistics"]
        self.assertEqual(8,len(set(s["frames"])))
        self.assertEqual(8*s["frame_bytes"],s["total_bytes"])
        self.assertLess(max(s["max_difference"].values()),1.e-12)
        self.assertEqual({k:v["changed"] for k,v in lock["models"].items()},
                         {k:(3 if k=="bias_g2" else 147) for k in lock["models"]})

    def test_panel(self):
        data = read(HERE,"results.json")
        self.assertEqual(data["seed"],(HERE/"seed.txt").read_text().strip())
        self.assertEqual(data["prior"],dict(unique=256,previous=656,common=0,last_672=0,training=0))
        self.assertEqual(data["reference"]["checkpoint_world_evaluations"],2048)
        self.assertEqual(data["adoptions"],0)
        self.assertEqual(data["test_updates"],0)
        self.assertFalse(data["raw"])
        self.assertTrue(data["guarded"])
        for k,r in data["statistics"].items():
            self.assertEqual(r["attempted"],r["fallback"]+r["verified_change"])
        self.assertEqual(data["statistics"]["cells8"]["verified_change"],11)
        for law,row in data["metrics"].items():
            plain,verified = (row["comparison"][k] for k in ("cells8","cells8_safe"))
            self.assertEqual(plain["gates"],dict(calls=False,mean=True,risk=True,strict=True))
            self.assertGreater(plain["delta"]["e6"]["J"][0],0)
            self.assertLess(plain["delta"]["adam"]["J"][0],0)
            self.assertGreater(plain["delta"]["adam"]["J"][1],0)
            self.assertTrue(verified["passed"])
            self.assertLess(verified["delta"]["cut"]["J"][1],0)
            for name in data["statistics"]:
                k = name+"_safe"
                self.assertEqual(row["mean_change"][k]["worse"],0)
                for measure,sgn in (("J",1),("mean",1),("calls",-1),("pooled_CVaR95",-1)):
                    vals = [sgn*row["point"][label][measure] for label in ("e6",k,"cut")]
                    self.assertEqual(vals,sorted(vals))

    def test_prefix_dominance(self):
        terminal = [(a,()) for a in (0,4,5)]
        forks = [(2,z) for z in product(terminal,repeat=3)]
        nodes = terminal+forks+[(1,(z,)) for z in forks]
        for a,b in product(nodes,repeat=2):
            if safe(a,b):
                self.assertTrue(safe(b,cut(a)))
                self.assertEqual(cut(a),cut(b))
