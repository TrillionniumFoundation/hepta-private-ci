from hashlib import sha256
from pathlib import Path
import unittest
from .replay_bias import PINS,REV
from .reproduce import read

HERE = Path(__file__).parent


class BiasPanels(unittest.TestCase):
    def test_scope(self):
        for k,d in PINS.items():
            self.assertEqual(sha256((HERE.parent/"recheck"/(k+"_snapshot.json")).read_bytes()).hexdigest(),d)
        overlap = read(HERE,"bias_overlap.json")
        self.assertEqual(overlap["checked"],672)
        self.assertEqual(overlap["checked"],sum(overlap["unique_by_group"].values()))
        self.assertEqual(overlap["prior"],dict(previous=656,common=0,unique=672))
        self.assertEqual(set(overlap["intersection"].values()),{0})

    def test_decisions(self):
        for i,n in ((4,96),(5,108)):
            a = read(HERE,f"reproduced_bias{i}.json")
            self.assertEqual(a["main"],REV)
            self.assertEqual(a["checked"],n)
            self.assertEqual(a["bootstrap"],4000)
            self.assertEqual(a["fits"]+a["gradients"]+a["new_worlds"]+a["adoptions"],0)
            self.assertEqual(set(a["rollback"].values()),{"rejected_and_restored_before_bytes"})
            for law,d in a["reports"].items():
                for k in a["rollback"]:
                    self.assertEqual(d[k],d["bias_g2"])
                    self.assertLess(d[k]["mean"],d["e6"]["mean"])
                    self.assertLess(d[k]["J"],d["e6"]["J"])
                    self.assertLess(d[k]["calls"],d["e6"]["calls"])
                    self.assertLess(d[k]["pooled_CVaR95"],d["e6"]["pooled_CVaR95"])
