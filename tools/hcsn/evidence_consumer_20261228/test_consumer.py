"""Additional contract checks independent of any large-model files."""
import unittest
from dataclasses import replace

import numpy as np

from .consume import ACTIONS, Q, bind, c, diagnose, identity


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.record = dict(parent=identity("parent"), patch=identity("patch"), width=8)
        self.table = dict(rows=[dict(rmse=.4)]*3 + [dict(rmse=.7)])
        self.port, self.head = bind(self.record, 2, identity(self.table), False)

    def test_unavailable_and_uncertain(self):
        for head, reason in ((self.head, "uncertainty_exceeds_threshold"),
                             (replace(self.head, calibration_artifact_digest=None),
                              "no_calibration_artifact")):
            scores = np.array([1., .2, -.2, .3])
            selected, preferred, result = diagnose(scores, scores, np.full(4, .8),
                                                    [1,1,1,1], head, self.port, self.table)
            self.assertEqual((selected, preferred, result.reason), (-1, 1, reason))

    def test_permission_mask_and_explicit_hold(self):
        scores = np.array([1., .3, .3, -.5])
        for legal, expected in (([0,1,1,0], 2), ([0,0,0,0], 0)):
            selected, _, result = diagnose(scores, scores, np.full(4, .5),
                                            legal, self.head, self.port, self.table)
            self.assertEqual((selected, result.selected_candidate), (expected, ACTIONS[expected]))
            self.assertEqual(result.authority, "advisory_only")

    def test_reject_typed_mismatch(self):
        legal = [c.Candidate(k, "action", True) for k in ACTIONS]
        for port in (replace(self.port, generation=1),
                     replace(self.port, objective_digest=identity("other"))):
            with self.assertRaises(c.ContractError):
                c.export_cell_head(self.head, port, [0.] * 5, 0., 0., legal)
        with self.assertRaises(c.ContractError):
            c.export_cell_head(self.head, self.port, [0.] * 5, 0., 0., legal[:-1])

    def test_q24_and_missing_data(self):
        self.assertEqual(c.quantize_q24([.5/Q, 1.5/Q, -1.5/Q]), (0,2,-2))
        for invalid in (float("nan"), -8.0001, 8.0001):
            with self.assertRaises(c.ContractError):
                c.quantize_q24([invalid])
        self.assertNotEqual(c.pack_projected_modalities({"a":1}, {"a":None}),
                            c.pack_projected_modalities({"a":1}, {"a":[0.]}))
