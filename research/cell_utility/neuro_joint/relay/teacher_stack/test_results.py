import json
from unittest import TestCase

import numpy as np

from ..teacher_transfer.streams import ARMS
from .lock import HERE
from .scoring import gates
from .select import FOLDS,HEADS,PENALTY,UNIFORM


class Validation(TestCase):
    def test_fits(self):
        lock = json.loads((HERE/"frozen.json").read_text())
        self.assertEqual(lock["source"],json.loads((HERE/"source.json").read_text()))
        self.assertEqual(len(lock["runs"]),6*4*3)
        for panel in lock["panels"].values():
            self.assertEqual(sum(panel["fold_tasks"]),panel["tasks"])
            self.assertEqual(sum(panel["fold_rows"]),panel["rows"])
            self.assertEqual(len(panel["fold_rows"]),FOLDS)
            self.assertGreater(min(panel["fold_rows"]),0)
        for row in lock["runs"].values():
            a = np.array(row["alpha"])
            self.assertTrue((a>=0.).all())
            self.assertAlmostEqual(a.sum(),1.)
            self.assertAlmostEqual(row["stack"]+PENALTY*((a-UNIFORM)**2).sum(),row["objective"])
            self.assertEqual(row["chosen"],HEADS[np.argmin(row["losses"])])
            self.assertLess(row["kkt"],1e-9)
            self.assertLessEqual(row["objective"],row["control"]+1e-12)
            self.assertLessEqual(row["objective"],row["uniform"]+1e-12)

    def test_scores(self):
        lock = json.loads((HERE/"frozen.json").read_text())
        result = json.loads((HERE/"results.json").read_text())
        self.assertEqual(lock["stamp"],result["stamp"])
        self.assertEqual(gates(result["panels"]),result["gates"])
        self.assertLess(result["drift"],1e-10)
        for panel in result["panels"].values():
            m = panel["metrics"]
            self.assertEqual(set(m),set(ARMS))
            for arm in ARMS:
                self.assertEqual(set(m[arm]),{*HEADS,"uniform","constant","selected","stack"})
                for value in m[arm].values():
                    self.assertTrue(0.<=value["hit"]<=1.)
                    self.assertTrue(0.<=value["brier"]<=1.)
            for key,stat in panel["effects"].items():
                control = m[key]["stack"] if key in ("first","second") else m["pair"]["residual"]
                self.assertAlmostEqual(stat["delta"],m["pair"]["stack"]["brier"]-control["brier"])
                self.assertLessEqual(stat["wins"],panel["tasks"])
                self.assertLessEqual(*stat["interval"])
