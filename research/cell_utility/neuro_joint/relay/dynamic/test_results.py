import json
import os
from unittest import TestCase,skipUnless

import numpy as np

from .fit import GRAPH, HERE, SEEDS, bytes_per_example, signatures
from .scoring import claims, run


class TestReplay(TestCase):
    def test_frozen(self):
        locked = json.loads((HERE/"frozen.json").read_text())
        self.assertEqual(locked["program"],signatures())
        for seed in SEEDS:
            report = locked["fits"][str(seed)]
            refs = report["refits"]
            self.assertEqual(len({v["order"] for v in refs.values()}),1)
            self.assertEqual(len({refs[k]["initial"] for k in GRAPH}),1)
            self.assertEqual(report["discovery"]["trainable"],1959)
            self.assertNotEqual(report["discovery"]["initial"],refs["dynamic"]["initial"])
            for arm in GRAPH:
                self.assertEqual(refs[arm]["trainable"],1638)
                self.assertEqual(bytes_per_example(arm),320)
                self.assertEqual(refs[arm]["forward_payload"],320*812200)
            self.assertEqual(refs["dynamic"]["reverse"],refs["parallel"]["reverse"])
            self.assertEqual(len(set(refs["dynamic"]["reverse"])),1)

    def test_result(self):
        locked = json.loads((HERE/"frozen.json").read_text())
        final = json.loads((HERE/"results.json").read_text())
        self.assertEqual(final["stamp"],locked["stamp"])
        self.assertEqual(final["tests"],claims(final["paired"],final["diagnostics"]))
        self.assertEqual(final["passed"],all(final["tests"].values()))
        for report in final["diagnostics"].values():
            self.assertEqual(report["disagreement"]["parallel"],0.)
            self.assertEqual(report["disagreement"]["invert"],1.)
        for name,change in final["paired"].items():
            for k in ("brier","hit"):
                expected = final["means"]["dynamic"][k]-final["means"][name][k]
                self.assertAlmostEqual(change[k][0],expected,places=13)
            self.assertAlmostEqual(np.mean(change["per_seed"]),change["brier"][0],places=13)
        for name in GRAPH:
            self.assertEqual(final["delivery"][name],320*42297)

    @skipUnless(os.environ.get("DYNAMIC_WORK") and os.environ.get("SGD_TREE"),"local fitted scratch required")
    def test_full(self):
        actual = run(os.environ["SGD_TREE"],os.environ["DYNAMIC_WORK"])
        self.assertEqual(actual,json.loads((HERE/"results.json").read_text()))
