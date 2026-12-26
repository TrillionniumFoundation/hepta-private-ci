"""Observed decision and invariant checks for both withdrawal sequences."""
from hashlib import sha256
import json
import unittest

import numpy as np

from . import comparison as c, matrix as m, study
from ..edge_replay import events, ticks
from ..order_windows import withdraw


class WithdrawalTest(unittest.TestCase):
    def test_strict_six_scores(self):
        baseline={"o4":[0.,0.,0.],"gpt":[0.,0.,0.]}
        self.assertTrue(c.quality(dict(baseline,gpt=[-.01,.01,.7]),baseline))
        self.assertFalse(c.quality(dict(baseline,o4=[.2,.1,-.0101]),baseline))

    def test_correction_indexes(self):
        ids=list(range(81))
        groups={k:[(dict(features=np.eye(64,dtype=np.uint8)[[k%64,(k+1)%64]]),np.array([1.,0.]))]
                for k in ids}
        with ticks.backend() as dll:
            before,_,_=c.prepare(dll,groups,ids,None,None)
            for live,anchors,drop in withdraw.drop_rosters(ids):
                row,edit,setup=c.prepare(dll,groups,ids,before,drop)
                self.assertEqual(len(live),len(row.data.sessions))
                self.assertEqual(len(anchors),row.data.anchors)
                self.assertEqual(len(edit.changed),setup["changes"])
                self.assertEqual(len(edit.deleted),2 if drop else 14)
                self.assertEqual(len(np.unique(edit.replace)),len(edit.replace))
                self.assertEqual(len(edit.replace),len(edit.deleted)+len(edit.changed))
                np.testing.assert_array_equal(before.x[edit.retained,:3],row.x[:,:3])
                ref=events.prepare(groups,ids)
                self.assertEqual(ref.anchors,15)
                np.testing.assert_array_equal(row.graph.sums,events.initial(row.data).sums)
                before=row

    def test_real_paths(self):
        path=study.HERE/"results.json"
        if not path.is_file():
            self.skipTest("recorded measurements absent")
        data=json.loads(path.read_bytes())
        prior=json.loads((study.HERE/"../edge_replay/results.json").read_bytes())
        self.assertEqual(data["rust"],prior["rust"])
        self.assertEqual(set(data["sources"]),set(study.FILES))
        for file,h in data["sources"].items():
            self.assertEqual(h,sha256((study.HERE/file).read_bytes()).hexdigest())
        self.assertEqual(set(data["trials"]),set(prior["scenarios"]))
        for case,steps in data["trials"].items():
            self.assertEqual([v["tasks"] for v in steps],[81,74,73,66,65,58,57])
            for i,v in enumerate(steps):
                gates=v["nonlinear"]
                baseline=gates["bp"]["rates"]
                self.assertAlmostEqual(gates["bp"]["meta"]["target"],gates["edit"]["meta"]["target"],places=6)
                for key,gate in gates.items():
                    self.assertEqual(gate["quality"],c.quality(gate["rates"],baseline))
                    if key!="stale_gate":
                        self.assertEqual(gate["meta"]["reached"],gate["meta"]["objective"]<=gate["meta"]["target"])
                self.assertEqual(set(v["fixed"]),set(m.KINDS))
                for kind,run in v["fixed"].items():
                    self.assertEqual(run["bytes"],530456 if kind=="join" else 34328)
                    self.assertEqual(set(run["comparisons"]),set(m.MODES))
                    for mode,details in run["comparisons"].items():
                        if mode.startswith("exact"):
                            for field in ("parameter_gap","gram_gap","rhs_gap","loss_gap","score_gap"):
                                self.assertEqual(details[field],0)
                        if details["margin"]>details["score_gap"]:
                            self.assertEqual(sum(details["flips"].values()),0)
                        if not sum(details["flips"].values()):
                            self.assertEqual(details["quality"],c.quality(run["rates"],baseline))
                if i:
                    ref=prior["scenarios"][case]["records"][i-1]
                    self.assertEqual(v["setup"]["changes"],ref["counts"]["changed"])
                    self.assertEqual(v["rows"]+v["removed"],steps[i-1]["rows"])
                    meta=gates["stale_gate"]["meta"]
                    self.assertLess(meta["head_delta_error"],1e-8)
                    self.assertLessEqual(meta["unaffected_gt_1e_minus_8"],v["rows"]-v["setup"]["changes"])
                    self.assertLessEqual(meta["hidden_gt_1e_minus_8"],meta["hidden_rows"])
                    self.assertLessEqual(meta["hidden_rows"],v["rows"])
