import json
from unittest import TestCase

import numpy as np

from .fit import HERE,signatures
from .scoring import decisions,FAMILIES
from .search import masks
from .wire import orient


class NaturalRecord(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = json.loads((HERE/"frozen.json").read_text())
        cls.r = json.loads((HERE/"results.json").read_text())

    def test_topology(self):
        f = self.f
        self.assertEqual(f["program"],signatures())
        self.assertEqual(self.r["stamp"],f["stamp"])
        old = json.loads((HERE.parent/"frozen.json").read_text())
        a = f["selection"]
        groups = masks(a["pick"],a["edge_order"],old["chosen"]["selected"])
        self.assertEqual(sum(x["holdout_dialogues"] for x in a["folds"]),
                         f["inputs"]["parts"]["A"]["dialogues"])
        for k,mask in groups.items():
            info = f["graphs"][k]
            runs,stats = orient(mask)
            self.assertEqual(info["edges"],list(map(list,runs)))
            self.assertEqual(len(runs)*16,info["traffic"])
            self.assertEqual(info["parameters"],321+info["traffic"])
            self.assertEqual(stats["maximum"],info["maximum"])

    def test_original_panel(self):
        old = json.loads((HERE.parent/"results.json").read_text())
        self.assertEqual(self.r["corpus"],old["corpus"])
        for k in ("additive","all","numeric","synthetic"):
            target = old["natural"]["scores"]["selected" if k=="synthetic" else k]
            difference = abs(self.r["scores"][k]["brier"]-target["brier"])
            self.assertLessEqual(difference,2*self.r["max_error"][k]+1e-12)

    def test_gates(self):
        a = self.r
        for k in FAMILIES:
            control = np.mean([a["scores"][f"{k}_{j}"]["brier"] for j in range(12)])
            self.assertAlmostEqual(control,a["scores"][k]["brier"],places=14)
        for k,pairs in a["paired"].items():
            for name,row in pairs.items():
                self.assertAlmostEqual(row["brier"][0],a["scores"][k]["brier"]-a["scores"][name]["brier"])
        self.assertEqual(a["gates"],decisions(a["paired"],a["max_error"]))
