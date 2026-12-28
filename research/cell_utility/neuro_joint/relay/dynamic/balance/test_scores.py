import json
import os
from unittest import TestCase,skipUnless

from ..fit import GRAPH
from .fit import HERE,signatures
from .scoring import assess,run


class Checkpoints(TestCase):
    def test_priced(self):
        old = json.loads((HERE.parent/"frozen.json").read_text())
        current = json.loads((HERE/"frozen.json").read_text())
        self.assertEqual(current["previous"],old["stamp"])
        self.assertEqual(current["program"],signatures())
        for s,report in current["logs"].items():
            for control in report.values():
                self.assertEqual(control["recenter"]["scan_bytes"],83762*32)
                for k in GRAPH:
                    new = control["arms"][k]
                    before = old["fits"][s]["refits"][k]
                    for field in ("initial","order","forward_payload","trainable"):
                        self.assertEqual(new[field],before[field])

    def test_deltas(self):
        q = json.loads((HERE/"results.json").read_text())
        self.assertEqual(q["tests"],assess(q["reports"],q["paired"]))
        self.assertEqual(q["passed"],all(q["tests"].values()))
        for name,v in q["summaries"].items():
            rows = v["scores"]
            fixed = (rows["forward"]["brier"]+rows["reverse"]["brier"])*.5
            self.assertAlmostEqual(v["benefit"],fixed-rows["dynamic"]["brier"],places=13)
            if name!="center":
                delta = q["paired"]["gain_"+name]["brier"][0]
                self.assertAlmostEqual(delta,q["summaries"]["center"]["benefit"]-v["benefit"],places=13)

    @skipUnless(all(os.environ.get(k) for k in ("SGD_TREE","DYNAMIC_WORK","BALANCE_WORK")),
                "pinned SGD and both fitted states required")
    def test_replay(self):
        got = run(os.environ["SGD_TREE"],os.environ["DYNAMIC_WORK"],os.environ["BALANCE_WORK"])
        self.assertEqual(got,json.loads((HERE/"results.json").read_text()))
